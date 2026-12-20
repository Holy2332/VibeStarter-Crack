"""Local preview host for the VibeStarter interface.

Serves the `app/` folder on 127.0.0.1 and injects `bridge.js`, a small
browser-side replacement for the desktop runtime used by the UI.

It also exposes a local tools API that runs the real Linux binaries
(vibestarter-engine, v3d) and returns their output as-is. On Windows the
binaries are run through WSL; on Linux they are run directly. If a binary is
missing or fails, the route returns its real error: nothing is simulated.

Run:  python serve.py [port]
Then: http://127.0.0.1:4173/

Tool settings (environment variables, all optional):
  VS_ENGINE       Linux path of vibestarter-engine (default /opt/vibestarter/bin/vibestarter-engine)
  VS_V3D          Linux path of v3d                (default /usr/local/bin/v3d)
  VS_WSL_DISTRO   WSL distribution to use          (default: WSL's default)
  VS_WSL_USER     WSL user                         (default root)
  VS_WORK         working folder for places, scenes and outputs (default ./work)
"""
import base64
import http.server
import json
import os
import re
import secrets
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.join(HERE, "app")
BRIDGE = os.path.join(HERE, "bridge.js")
INDEX = os.path.join(APP_DIR, "index.html")
BRIDGE_TAG = '<script src="/app-bridge.js"></script>'

# ---- local tools ------------------------------------------------------------
ENGINE = os.environ.get("VS_ENGINE", "/opt/vibestarter/bin/vibestarter-engine")
V3D = os.environ.get("VS_V3D", "/usr/local/bin/v3d")
WSL_DISTRO = os.environ.get("VS_WSL_DISTRO", "")
WSL_USER = os.environ.get("VS_WSL_USER", "root")
WORK = os.path.abspath(os.environ.get("VS_WORK", os.path.join(HERE, "work")))
ON_WINDOWS = os.name == "nt"

MAX_BODY = 64 * 1024 * 1024      # request body
MAX_STDOUT = 4 * 1024 * 1024     # bytes of stdout kept
MAX_STDERR = 64 * 1024           # bytes of stderr kept
MAX_IMAGE = 16 * 1024 * 1024     # PNG returned inline
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
PLACE_EXT = (".rbxlx", ".rbxl", ".rbxm", ".rbxmx")


class ToolError(Exception):
    """An input or tool error, returned to the caller with an HTTP status."""

    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.message = message
        self.extra = extra


def name_arg(body, key, default=None):
    v = body.get(key, default)
    if not isinstance(v, str) or not NAME_RE.match(v):
        raise ToolError(400, f"'{key}' must be a name: letters, digits, - and _ (max 64)")
    return v


def int_arg(body, key, lo, hi, default=None):
    v = body.get(key, default)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise ToolError(400, f"'{key}' must be an integer between {lo} and {hi}")
    return v


def text_arg(body, key, max_len, required=True):
    v = body.get(key)
    if v is None and not required:
        return None
    if not isinstance(v, str) or len(v) > max_len:
        raise ToolError(400, f"'{key}' must be text of at most {max_len} characters")
    return v


def inside_work(*parts):
    """Join under WORK and refuse anything that would leave it."""
    p = os.path.abspath(os.path.join(WORK, *parts))
    if os.path.commonpath([p, WORK]) != WORK:
        raise ToolError(400, "path outside the working folder")
    return p


def to_tool_path(p):
    """Host path -> path seen by the binary (WSL /mnt/<drive>/... on Windows)."""
    if not ON_WINDOWS:
        return p
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", p)
    if not m:
        raise ToolError(500, f"cannot map path for WSL: {p}")
    return "/mnt/" + m.group(1).lower() + "/" + m.group(2).replace("\\", "/")


def run_tool(binary, args, cwd, stdin_text=None, timeout=120):
    """Run a Linux binary (through WSL on Windows) and return its real result."""
    os.makedirs(cwd, exist_ok=True)
    if ON_WINDOWS:
        cmd = ["wsl.exe"]
        if WSL_DISTRO:
            cmd += ["-d", WSL_DISTRO]
        if WSL_USER:
            cmd += ["-u", WSL_USER]
        cmd += ["--cd", to_tool_path(cwd), "-e", binary] + args
        popen_cwd = None
    else:
        cmd = [binary] + args
        popen_cwd = cwd
    try:
        proc = subprocess.run(
            cmd, cwd=popen_cwd, input=(stdin_text or "").encode("utf-8"),
            capture_output=True, timeout=timeout,
        )
    except FileNotFoundError as e:
        raise ToolError(503, f"tool not available: {e}", tool=binary)
    except subprocess.TimeoutExpired as e:
        raise ToolError(504, f"tool timed out after {timeout} s", tool=binary,
                        stdout=_clip(e.stdout or b"", MAX_STDOUT)[0],
                        stderr=_clip(e.stderr or b"", MAX_STDERR)[0])
    out, out_cut = _clip(proc.stdout, MAX_STDOUT)
    err, err_cut = _clip(proc.stderr, MAX_STDERR)
    res = {"tool": os.path.basename(binary), "exit_code": proc.returncode,
           "stdout": out, "stderr": err, "truncated": out_cut or err_cut}
    parsed = _parse_json(out)
    if parsed is not None:
        res["json"] = parsed
    # On Windows, a missing binary inside WSL shows up as an exec failure.
    if ON_WINDOWS and proc.returncode != 0 and not out and re.search(
            r"execvpe|No such file|not found|is not recognized|WSL", err, re.I):
        raise ToolError(503, "tool not available: " + (err.strip() or "WSL error"), tool=binary,
                        exit_code=proc.returncode)
    return res


def _clip(data, limit):
    cut = len(data) > limit
    data = data[:limit]
    # wsl.exe writes its own messages in UTF-16; the tools write UTF-8.
    if ON_WINDOWS and data.count(b"\x00") > len(data) // 4:
        return data.decode("utf-16-le", errors="replace").replace("\x00", ""), cut
    return data.decode("utf-8", errors="replace"), cut


def _parse_json(text):
    """Whole stdout as JSON, else one JSON value per line, else None."""
    t = text.strip()
    if not t:
        return None
    try:
        return json.loads(t)
    except ValueError:
        pass
    lines = []
    for ln in t.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            lines.append(json.loads(ln))
        except ValueError:
            return None
    return lines or None


def read_png(path):
    if not os.path.isfile(path):
        return None
    if os.path.getsize(path) > MAX_IMAGE:
        return {"error": "image too large to return inline", "bytes": os.path.getsize(path)}
    with open(path, "rb") as f:
        return {"bytes": os.path.getsize(path), "png_base64": base64.b64encode(f.read()).decode("ascii")}


# ---- routes -----------------------------------------------------------------
def place_path(body):
    name = text_arg(body, "place", 80)
    base, ext = os.path.splitext(name)
    if ext.lower() not in PLACE_EXT or not NAME_RE.match(base):
        raise ToolError(400, "'place' must be a name uploaded with /api/places (e.g. game.rbxlx)")
    p = inside_work("places", name)
    if not os.path.isfile(p):
        raise ToolError(404, f"place not found: {name} (upload it with POST /api/places)")
    return p


def api_places(body):
    name = text_arg(body, "name", 80)
    base, ext = os.path.splitext(name)
    if ext.lower() not in PLACE_EXT or not NAME_RE.match(base):
        raise ToolError(400, "'name' must be <name>.rbxlx, .rbxl, .rbxm or .rbxmx")
    data = text_arg(body, "content_base64", MAX_BODY)
    try:
        raw = base64.b64decode(data, validate=True)
    except ValueError:
        raise ToolError(400, "'content_base64' is not valid base64")
    p = inside_work("places", name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(raw)
    return 200, {"place": name, "bytes": len(raw)}


def api_engine_version(_body):
    return 200, run_tool(ENGINE, ["version"], inside_work("engine"), timeout=30)


def api_engine_run(body):
    place = place_path(body)
    until = text_arg(body, "until", 1024)
    args = ["client-run", "--until", until]
    for key, flag, hi in (("max_steps", "--max-steps", 10_000_000), ("width", "--width", 8192), ("height", "--height", 8192)):
        v = int_arg(body, key, 1, hi)
        if v is not None:
            args += [flag, str(v)]
    args.append(to_tool_path(place))
    return 200, run_tool(ENGINE, args, inside_work("engine"), timeout=180)


def api_engine_ui(body):
    place = place_path(body)
    args = ["ui-layout", to_tool_path(place)]
    v = int_arg(body, "steps", 0, 1_000_000)
    if v is not None:
        args += ["--steps", str(v)]
    v = int_arg(body, "settle", 0, 1_000_000)
    if v is not None:
        args += ["--settle", str(v)]
    if body.get("inputs") is not None:
        args += ["--inputs", json.dumps(body["inputs"], separators=(",", ":"))]
    out_dir = inside_work("engine", "ui")
    img = None
    if body.get("image"):
        img = os.path.join(out_dir, "ui-" + secrets.token_hex(6) + ".png")
        args += ["--image", to_tool_path(img)]
    res = run_tool(ENGINE, args, out_dir, timeout=180)
    if img:
        res["image"] = read_png(img)
        try:
            os.remove(img)
        except OSError:
            pass
    return 200, res


def scene_dir(body):
    return inside_work("v3d", name_arg(body, "scene", "default"))


def v3d_args(sdir, rest):
    return ["--json", "--scene", to_tool_path(os.path.join(sdir, "scene.v3d"))] + rest


def api_v3d_version(_body):
    return 200, run_tool(V3D, ["--version"], inside_work("v3d"), timeout=30)


def api_v3d_new(body):
    sdir = scene_dir(body)
    rest = ["new"]
    profile = body.get("profile")
    if profile is not None:
        rest.append(name_arg(body, "profile"))
    style = body.get("style")
    if style is not None:
        if style not in ("stud", "lowpoly"):
            raise ToolError(400, "'style' must be stud or lowpoly")
        rest.append("style=" + style)
    if body.get("force"):
        rest.append("--force")
    return 200, run_tool(V3D, v3d_args(sdir, rest), sdir, timeout=60)


def api_v3d_run(body):
    sdir = scene_dir(body)
    script = text_arg(body, "script", 1024 * 1024)
    rest = ["run", "-"]
    if body.get("fresh"):
        rest.append("--fresh")
    if body.get("check"):
        rest.append("--check")
    return 200, run_tool(V3D, v3d_args(sdir, rest), sdir, stdin_text=script, timeout=300)


def api_v3d_look(body):
    sdir = scene_dir(body)
    opts = text_arg(body, "options", 1024, required=False) or "view=hero"
    words = [w for w in opts.split() if not w.startswith("out=")]
    out = "look-" + secrets.token_hex(6) + ".png"
    res = run_tool(V3D, v3d_args(sdir, ["look"] + words + ["out=" + out]), sdir, timeout=180)
    p = os.path.join(sdir, out)
    res["image"] = read_png(p)
    try:
        os.remove(p)
    except OSError:
        pass
    return 200, res


def api_v3d_publish(body):
    sdir = scene_dir(body)
    pkg = name_arg(body, "package", "pkg")
    rest = ["publish", pkg]
    if body.get("name") is not None:
        rest.append("name=" + name_arg(body, "name"))
    allow = body.get("allow")
    if allow is not None:
        if not isinstance(allow, str) or not re.match(r"^[A-Za-z0-9_-]+:[a-z]+(,[a-z]+)*$", allow):
            raise ToolError(400, "'allow' must look like <object>:<fault>[,<fault>]")
        rest.append("allow=" + allow)
    res = run_tool(V3D, v3d_args(sdir, rest), sdir, timeout=300)
    pdir = os.path.join(sdir, pkg)
    if res["exit_code"] == 0 and os.path.isdir(pdir):
        files = []
        for root, _dirs, names in os.walk(pdir):
            for n in names:
                fp = os.path.join(root, n)
                files.append({"file": os.path.relpath(fp, pdir).replace("\\", "/"), "bytes": os.path.getsize(fp)})
        res["package"] = {"name": pkg, "files": sorted(files, key=lambda x: x["file"])}
        mp = os.path.join(pdir, "manifest.json")
        if os.path.isfile(mp) and os.path.getsize(mp) <= MAX_STDOUT:
            with open(mp, encoding="utf-8") as f:
                try:
                    res["package"]["manifest"] = json.load(f)
                except ValueError as e:
                    res["package"]["manifest_error"] = str(e)
    return 200, res


def api_tools(_body):
    """Which tools answer right now (each one's real version output or error)."""
    out = {}
    for key, fn in (("engine", api_engine_version), ("v3d", api_v3d_version)):
        try:
            out[key] = {"available": True, "result": fn({})[1]}
        except ToolError as e:
            out[key] = {"available": False, "error": e.message}
    return 200, out


GET_ROUTES = {
    "/api/tools": api_tools,
    "/api/engine/version": api_engine_version,
    "/api/v3d/version": api_v3d_version,
}
POST_ROUTES = {
    "/api/places": api_places,
    "/api/engine/run": api_engine_run,
    "/api/engine/ui": api_engine_ui,
    "/api/v3d/new": api_v3d_new,
    "/api/v3d/run": api_v3d_run,
    "/api/v3d/look": api_v3d_look,
    "/api/v3d/publish": api_v3d_publish,
}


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

    def _json(self, code, obj):
        return self._send(code, json.dumps(obj, ensure_ascii=False))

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

    def _api(self, fn, body):
        try:
            code, obj = fn(body)
        except ToolError as e:
            return self._json(e.status, {"error": e.message, **e.extra})
        except Exception as e:  # unexpected: report it, do not hide it
            return self._json(500, {"error": f"{type(e).__name__}: {e}"})
        return self._json(code, obj)

    def _same_origin(self):
        # Only the page served here (or a local script without Origin) may call the API.
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        return origin is None or origin == f"http://{host}"

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/"):
            fn = GET_ROUTES.get(path)
            if not fn:
                return self._json(404, {"error": f"unknown route {path}"})
            if not self._same_origin():
                return self._json(403, {"error": "origin refused"})
            return self._api(fn, {})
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

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        fn = POST_ROUTES.get(path)
        if not fn:
            return self._json(404, {"error": f"unknown route {path}"})
        if not self._same_origin():
            return self._json(403, {"error": "origin refused"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0 or n > MAX_BODY:
            return self._json(413, {"error": f"body must be at most {MAX_BODY} bytes"})
        raw = self.rfile.read(n) if n else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            return self._json(400, {"error": "body must be JSON"})
        if not isinstance(body, dict):
            return self._json(400, {"error": "body must be a JSON object"})
        return self._api(fn, body)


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
