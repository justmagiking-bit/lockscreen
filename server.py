"""Reads the word shown in the search box of your trick page."""
import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

SECRET = os.environ["SECRET_KEY"]          # a long password you make up
APP = os.environ["APP_ORIGIN"]             # e.g. https://yourname.github.io
TARGET = os.environ["TARGET_URL"]          # your full link, including the !
lock = threading.Lock()                    # one browser at a time (low memory)

READ = """() => [...document.querySelectorAll('input:not([type=hidden]):not([type=submit]):not([type=button]),textarea')]
  .map(e => e.value.trim()).find(v => v) || null"""

def read_word():
    with lock, sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            page = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True).new_page()
            found = []
            def watch(req):                # catches a jump to a ?q= search page
                q = parse_qs(urlparse(req.url).query).get("q")
                if req.is_navigation_request() and q:
                    found.append(q[0])
            page.on("request", watch)
            page.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_())
            page.goto(TARGET, wait_until="domcontentloaded", timeout=30000)
            for _ in range(40):            # wait up to about 20 seconds
                if found:
                    return found[0]
                try:
                    word = page.evaluate(READ)
                    if word:
                        return word
                except Exception:
                    pass                   # the page is changing
                page.wait_for_timeout(500)
            return None
        finally:
            browser.close()

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "X-Key")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.reply(200, {})

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        if self.path != "/word" or self.headers.get("X-Key") != SECRET:
            return self.reply(403, {"error": "Wrong address or server key."})
        try:
            word = read_word()
        except Exception as e:
            print(e, flush=True)
            return self.reply(502, {"error": "Could not open the page."})
        if not word:
            return self.reply(404, {"error": "No word found on the page."})
        self.reply(200, {"word": word})

ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), Handler).serve_forever()
