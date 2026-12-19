"""Local preview host for the VibeStarter interface.

Serves the `app/` folder on 127.0.0.1 and injects `bridge.js`, a small
browser-side replacement for the desktop runtime used by the UI.

Run:  python serve.py [port]
Then: http://127.0.0.1:4173/
"""
import http.server
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(HERE, "app")
BRIDGE = os.path.join(HERE, "bridge.js")
INDEX = os.path.join(APP_DIR, "index.html")
BRIDGE_TAG = '<script src="/app-bridge.js"></script>'


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=APP_DIR, **kw)

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def _serve_index(self):
        with open(INDEX, encoding="utf-8") as f:
            html = f.read()
        if BRIDGE_TAG not in html:
            marker = '<script type="module"'
            if marker in html:
                html = html.replace(marker, BRIDGE_TAG + "\n    " + marker, 1)
            else:
                html = html.replace("</head>", BRIDGE_TAG + "\n</head>", 1)
        return self._send(200, html, "text/html; charset=utf-8")

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self._serve_index()
        if path == "/app-bridge.js":
            with open(BRIDGE, "rb") as f:
                return self._send(200, f.read(), "application/javascript; charset=utf-8")
        # Client-side routes such as /workspace should reload the app shell.
        has_ext = bool(os.path.splitext(path)[1])
        if not has_ext and not path.startswith(("/assets/", "/preview/")):
            return self._serve_index()
        return super().do_GET()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"VibeStarter local preview: http://127.0.0.1:{port}/", flush=True)
    print("Ctrl+C pour arreter.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
