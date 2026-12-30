"""Verify anonymous source and clip attribution with local browser and Flask tests.
Run from repo: PYTHONPATH=. python tests/test_marketing_attribution.py
All external browser requests are blocked; API requests are mocked.
"""
import contextlib
import http.server
import io
import os
import threading
import unittest
from functools import partial
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from test_conversion_clarity import Handler, ROOT

with patch.dict(os.environ, {"NOVA_MEMBERSHIP_ENABLED": "0"}):
    from server import app

class MarketingAttribution(unittest.TestCase):
    def test_server_allowlists(self):
        origin = 'https://nova.local'
        with patch.dict(os.environ, {"RAILWAY_ENVIRONMENT_NAME": "nova-v15-test", "NOVA_SITE_URL": origin}), app.test_client() as client:
            for source, clip, expected in [
                ('reco', 'tool-handoff', ' clip=tool-handoff'),
                ('facebook', 'wrong-engine', ' clip=wrong-engine'),
                ('facebook', 'used-car-check', ' clip=used-car-check'),
                ('facebook', 'person@example.invalid\nforged line', ''),
                ('facebook', None, ''),
                ('google', 'wrong-engine', ''),
                ('reco', ['wrong-engine'], ''),
            ]:
                with self.subTest(source=source, clip=clip):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        res = client.post('/api/nova-funnel', json={'event':'visit','source':source,'clip':clip}, headers={'Origin':origin})
                    self.assertEqual(res.status_code, 204)
                    self.assertEqual(output.getvalue(), f'nova_funnel event=visit source={source}{expected}\n')
            self.assertEqual(client.post('/api/nova-funnel', json={'event':'visit','source':'unknown'}, headers={'Origin':origin}).status_code, 400)
            self.assertEqual(client.post('/api/nova-funnel', json={'event':'visit','source':'reco'}, headers={'Origin':'https://not-nova.invalid'}).status_code, 403)
            self.assertEqual(client.post('/api/nova-funnel', json={'event':'visit','source':'reco'}, headers={'Origin':origin}).status_code, 204)

    def test_browser_campaigns_and_failure_retries(self):
        server = http.server.ThreadingHTTPServer(('127.0.0.1',0), partial(Handler,directory=str(ROOT)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.environ.get('NOVA_TEST_CHROMIUM'),args=['--no-sandbox'])
                try:
                    for query, expected, retry in [
                        ('utm_source=reco&utm_content=tool-handoff',{'source':'reco','clip':'tool-handoff'},True),
                        ('utm_source=facebook&utm_content=tool-handoff',{'source':'facebook','clip':'tool-handoff'},False),
                        ('utm_source=facebook&utm_content=wrong-engine',{'source':'facebook','clip':'wrong-engine'},False),
                        ('utm_source=instagram&utm_content=used-car-check',{'source':'instagram','clip':'used-car-check'},False),
                        ('utm_source=facebook&utm_content=unknown',{'source':'facebook'},False),
                        ('utm_source=unknown&utm_content=tool-handoff',{'source':'other'},False),
                        ('utm_content=tool-handoff',{'source':'direct'},False),
                        ('utm_source=facebook',{'source':'facebook'},False),
                        ('utm_source=google&utm_content=tool-handoff',{'source':'google'},False),
                    ]:
                        with self.subTest(query=query):
                            context = browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
                            payloads=[]
                            def mock(route):
                                url=route.request.url
                                if not url.startswith(base+'/'):
                                    route.abort(); return
                                path=url[len(base):].split('?')[0]
                                if not path.startswith('/api/'):
                                    route.continue_(); return
                                if path=='/api/nova-funnel':
                                    payload=route.request.post_data_json;payloads.append(payload)
                                    if retry and len(payloads)==1: route.fulfill(status=403,body='')
                                    else: route.fulfill(status=204,body='')
                                elif path=='/api/membership/status': route.fulfill(json={'enabled':True,'signedIn':False,'cardFreeTrial':True})
                                else: route.fulfill(status=404,body='')
                            context.route('**/*',mock)
                            page=context.new_page()
                            with page.expect_response(lambda r:'/api/nova-funnel' in r.url): page.goto(base+'/?'+query)
                            if retry:
                                self.assertIsNone(page.evaluate("sessionStorage.getItem('nova-funnel:visit')"))
                                # Reload under a *different* valid attribution. Original source/clip must persist.
                                page.goto(base+'/?utm_source=facebook&utm_content=wrong-engine')
                            page.wait_for_function("sessionStorage.getItem('nova-funnel:visit') === '1'")
                            page.evaluate("trackNovaFunnel('first_answer')")
                            page.wait_for_function("sessionStorage.getItem('nova-funnel:first_answer') === '1'")
                            self.assertEqual(payloads, [{'event':'visit',**expected}]*(2 if retry else 1)+[{'event':'first_answer',**expected}])
                            context.close()
                finally: browser.close()
        finally:
            server.shutdown()
            server.server_close()

if __name__=='__main__': unittest.main()
