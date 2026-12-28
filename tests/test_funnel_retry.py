"""Test anonymous analytics retry/dedupe against the actual local Nova page.

Run locally: python tests/test_funnel_retry.py
Requires Python playwright and Chromium. Set NOVA_TEST_CHROMIUM to override
the executable. No production API or external requests are allowed.
"""
import http.server
import os
import threading
from collections import Counter
from functools import partial

from playwright.sync_api import sync_playwright
from test_conversion_clarity import Handler, ROOT

def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("NOVA_TEST_CHROMIUM"), args=["--no-sandbox"])
            try:
                context = browser.new_context()
                attempts = Counter()
                accepted = Counter()
                sources = {}
                def mock(route):
                    url = route.request.url
                    if not url.startswith(base + "/"):
                        route.abort()
                        return
                    path = url[len(base):].split("?")[0]
                    if not path.startswith("/api/"):
                        route.continue_()
                    elif path == "/api/membership/status":
                        route.fulfill(json={"enabled": True, "signedIn": False, "cardFreeTrial": True})
                    elif path == "/api/nova-funnel":
                        payload = route.request.post_data_json
                        event = payload["event"]
                        assert set(payload) == {"event", "source"}, payload
                        attempts[event] += 1
                        sources.setdefault(event, []).append(payload["source"])
                        if attempts[event] == 1 and event == "visit":
                            route.fulfill(status=403, body="")
                        elif attempts[event] == 1 and event in {"first_answer", "email_verified"}:
                            route.abort("failed")
                        else:
                            accepted[event] += 1
                            route.fulfill(status=204, body="")
                    else:
                        route.fulfill(status=404, body="")
                context.route("**/*", mock)
                page = context.new_page()
                with page.expect_response(lambda r: "/api/nova-funnel" in r.url and r.status == 403):
                    page.goto(base + "?utm_source=facebook")
                page.wait_for_function("sessionStorage.getItem('nova-funnel:pending:visit') === '1'")
                assert page.evaluate("sessionStorage.getItem('nova-funnel:visit')") is None
                with page.expect_event("requestfailed", predicate=lambda request: "/api/nova-funnel" in request.url):
                    # Concurrent calls must not duplicate an in-flight request.
                    page.evaluate("() => { trackNovaFunnel('first_answer'); trackNovaFunnel('first_answer'); }")
                assert page.evaluate("sessionStorage.getItem('nova-funnel:first_answer')") is None
                assert page.evaluate("sessionStorage.getItem('nova-funnel:pending:first_answer')") == "1"
                assert attempts["first_answer"] == 1
                page.evaluate("() => { trackNovaFunnel('membership_opened'); trackNovaFunnel('membership_opened'); }")
                page.wait_for_function("sessionStorage.getItem('nova-funnel:membership_opened') === '1'")
                assert attempts["membership_opened"] == accepted["membership_opened"] == 1
                # Reload without the campaign query; retry previously failed stages
                # automatically and retain first-touch attribution.
                page.goto(base)
                page.wait_for_function("sessionStorage.getItem('nova-funnel:visit') === '1' && sessionStorage.getItem('nova-funnel:first_answer') === '1'")
                assert attempts["visit"] == attempts["first_answer"] == 2, attempts
                assert accepted["visit"] == accepted["first_answer"] == 1, accepted
                for stage in ["visit", "first_answer", "membership_opened"]:
                    assert page.evaluate(f"sessionStorage.getItem('nova-funnel:pending:{stage}')") is None
                    assert all(s == "facebook" for s in sources[stage]), sources
                # Reconnect recovery without reload; allow request failure callback
                # to settle before dispatching the browser's online event.
                with page.expect_event("requestfailed", predicate=lambda request: "/api/nova-funnel" in request.url):
                    page.evaluate("trackNovaFunnel('email_verified')")
                page.wait_for_timeout(100)
                assert page.evaluate("sessionStorage.getItem('nova-funnel:email_verified')") is None
                page.evaluate("window.dispatchEvent(new Event('online'))")
                page.wait_for_function("sessionStorage.getItem('nova-funnel:email_verified') === '1'")
                assert attempts["email_verified"] == 2 and accepted["email_verified"] == 1
                # Accepted events are not resent on duplicate calls, online, or reload.
                page.evaluate("() => { ['visit', 'first_answer', 'membership_opened', 'email_verified', 'unknown'].forEach(trackNovaFunnel); window.dispatchEvent(new Event('online')); }")
                page.goto(base)
                page.wait_for_timeout(250)
                assert attempts == {"visit": 2, "first_answer": 2, "membership_opened": 1, "email_verified": 2}, attempts
                assert accepted == {"visit": 1, "first_answer": 1, "membership_opened": 1, "email_verified": 1}, accepted
                print("PASS 403 and network-error recovery across reload, reconnect recovery, in-flight and acknowledged dedupe, first-touch attribution, anonymous payload")
            finally:
                browser.close()
    finally:
        server.shutdown()

if __name__ == "__main__":
    main()
