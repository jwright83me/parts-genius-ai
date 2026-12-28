"""Browser regression test. Run locally: python tests/test_conversion_clarity.py.

Requires Python playwright and Chromium. Set NOVA_TEST_CHROMIUM to override the Chromium executable. Uses only local HTML/assets and
mocked API responses. All external requests are blocked.
"""
import http.server
import os
import threading
from functools import partial
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("NOVA_TEST_CHROMIUM"), args=["--no-sandbox"])
            try:
                for card_free in [True, False]:
                    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                    events = []
                    calls = []
                    def mock(route):
                        url = route.request.url
                        if not url.startswith(base + "/"):
                            route.abort()
                            return
                        path = url[len(base):].split("?")[0]
                        if not path.startswith("/api/"):
                            route.continue_()
                            return
                        calls.append(path)
                        if path == "/api/membership/status":
                            route.fulfill(json={"enabled": True, "signedIn": False, "cardFreeTrial": card_free, "guestPreviewComplete": False})
                        elif path == "/api/guest/diagnose":
                            route.fulfill(json={"answer": "Mock diagnostic answer: check the battery connection first."})
                        elif path == "/api/nova-funnel":
                            events.append(route.request.post_data_json["event"])
                            route.fulfill(json={"ok": True})
                        else:
                            route.fulfill(status=404, json={"error": "Mock API only"})
                    context.route("**/*", mock)
                    page = context.new_page()
                    page.goto(base)
                    expect(page.locator("#nova-guest-type")).to_be_visible(timeout=12000)
                    page.locator("#nova-guest-type").click()
                    page.locator("#nova-guest-input").fill("2020 Dodge Challenger 6.4L")
                    page.locator("#nova-guest-form button[type=submit]").click()
                    expect(page.locator("#nova-guest-input")).to_have_attribute("placeholder", "Example: It clicks rapidly and won’t start")
                    page.locator("#nova-guest-input").fill("It clicks rapidly and will not start")
                    page.locator("#nova-guest-form button[type=submit]").click()
                    expect(page.locator("#nova-guest-answer")).to_contain_text("Mock diagnostic answer")
                    expect(page.locator("#nova-guest-continue")).to_have_text("Start 3-Day Free Trial")
                    expect(page.locator("#nova-guest-continue")).to_be_visible()
                    terms = page.locator("#nova-guest-trial-terms")
                    expect(terms).to_contain_text("$9.99/month")
                    if card_free:
                        expect(terms).to_contain_text("No card required to start")
                        expect(terms).to_contain_text("trial ends automatically")
                    else:
                        expect(terms).to_contain_text("A card is required")
                        expect(terms).to_contain_text("Cancel before the trial ends")
                    page.locator("#nova-guest-continue").click()
                    expect(page.locator("#nova-membership")).to_be_visible()
                    expect(page.locator("#nova-membership-terms")).to_contain_text("No card required" if card_free else "A card is required")
                    expect(page.locator("#nova-membership-terms")).to_contain_text("$9.99")
                    page.wait_for_timeout(250)
                    for stage in ["visit", "preview_started", "first_answer", "membership_opened"]:
                        assert events.count(stage) == 1, f"{stage}: {events}"
                    page.keyboard.press("Escape")
                    page.locator("#nova-guest-continue").click()
                    expect(page.locator("#nova-membership")).to_be_visible()
                    page.wait_for_timeout(200)
                    assert events.count("membership_opened") == 1
                    assert not any(x in calls for x in ["/api/membership/code", "/api/membership/checkout", "/api/membership/verify"]), calls
                    print(f"PASS mobile guest → diagnosis → membership, cardFreeTrial={card_free}; tracked events once: {events}")
                    context.close()
            finally:
                browser.close()
    finally:
        server.shutdown()

if __name__ == "__main__":
    main()
