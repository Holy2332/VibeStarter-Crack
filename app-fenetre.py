#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
app-fenetre.py - ouvre l'interface VibeStarter dans une vraie fenetre.

Le serveur local (serve.py) tourne dans le meme processus, puis une fenetre
navigateur en mode application s'ouvre sur http://127.0.0.1:<port>/ :
pas d'onglet, pas de barre d'adresse, pas de bouton retour — une fenetre.

Utilise Chrome ou Edge (mode --app). Sinon, ouvre le navigateur par defaut.

Lancement :  python app-fenetre.py [port]
"""
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
import http.server
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(HERE, "app")
BRIDGE = os.path.join(HERE, "bridge.js")
INDEX = os.path.join(APP_DIR, "index.html")
BRIDGE_TAG = '<script src="/app-bridge.js"></script>'

WINDOW_NAME = "VibeStarter Local"
WINDOW_SIZE = "1280,860"

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
CANDIDATES_LINUX = ["google-chrome", "chromium", "chromium-browser", "microsoft-edge"]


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
        has_ext = bool(os.path.splitext(path)[1])
        if not has_ext and not path.startswith(("/assets/", "/preview/")):
            return self._serve_index()
        return super().do_GET()


def find_browser():
    if os.name == "nt":
        for c in CANDIDATES:
            if os.path.isfile(c):
                return c
    else:
        for c in CANDIDATES_LINUX:
            p = shutil.which(c)
            if p:
                return p
    return None


def open_window(url):
    br = find_browser()
    if not br:
        # pas de Chrome/Edge : navigateur par defaut
        webbrowser.open(url)
        return False

    profile = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                           "VibeStarterLocal", "window-profile")
    os.makedirs(profile, exist_ok=True)

    args = [
        br,
        f"--app={url}",
        f"--window-size={WINDOW_SIZE}",
        f"--user-data-dir={profile}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,msEdgeTranslate",
    ]
    try:
        if os.name == "nt":
            subprocess.Popen(args, close_fds=True)
        else:
            subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        webbrowser.open(url)
        return False


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"

    print(f"{WINDOW_NAME} : {url}", flush=True)
    print("Ferme cette fenetre (ou Ctrl+C) pour quitter.", flush=True)

    def serve():
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    time.sleep(0.6)

    used_app = open_window(url)
    if used_app:
        print("Fenetre ouverte (mode application, sans onglet).", flush=True)
    else:
        print("Aucun Chrome/Edge trouve : ouvert dans le navigateur par defaut.", flush=True)

    try:
        while t.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    server.shutdown()


if __name__ == "__main__":
    main()
