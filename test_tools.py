"""Proves that the local API runs the real tools and reports their output.

Starts serve.py on a free port, then, through its HTTP routes:
  1. /api/tools            -> which tools answer (real version output or error)
  2. vibestarter-engine    -> uploads a tiny place whose LocalScript prints a
                              random marker, runs client-run --until <marker>,
                              and checks the marker comes back in the output
  3. v3d                   -> new scene, runs a one-line script, checks exit 0

Run:  python test_tools.py
Exit: 0 all available tools passed, 1 a tool ran and failed, 2 no tool available.
"""
import base64
import json
import secrets
import sys
import threading
import urllib.error
import urllib.request

import serve

MARKER = "vs-test-" + secrets.token_hex(4)

PLACE = f"""<roblox version="4">
  <Item class="StarterPlayer" referent="RBX1">
    <Properties><string name="Name">StarterPlayer</string></Properties>
    <Item class="StarterPlayerScripts" referent="RBX2">
      <Properties><string name="Name">StarterPlayerScripts</string></Properties>
      <Item class="LocalScript" referent="RBX3">
        <Properties>
          <string name="Name">VsTest</string>
          <ProtectedString name="Source"><![CDATA[print("{MARKER}")]]></ProtectedString>
        </Properties>
      </Item>
    </Item>
  </Item>
</roblox>
"""


def call(base, method, route, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + route, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8") or "{}")


def show(title, obj):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    print(f"--- {title}\n{text[:3000]}{' ...' if len(text) > 3000 else ''}")


def main():
    server = serve.http.server.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"serve.py on {base}  (work folder: {serve.WORK})")

    status, tools = call(base, "GET", "/api/tools")
    show("GET /api/tools", tools)
    ran, failed = 0, 0

    if tools.get("engine", {}).get("available"):
        ran += 1
        code, up = call(base, "POST", "/api/places", {
            "name": "vs-test.rbxlx",
            "content_base64": base64.b64encode(PLACE.encode("utf-8")).decode("ascii"),
        })
        show("POST /api/places", up)
        code, res = call(base, "POST", "/api/engine/run", {
            "place": "vs-test.rbxlx", "until": MARKER, "max_steps": 600,
        })
        show("POST /api/engine/run", res)
        if code == 200 and MARKER in json.dumps(res.get("json")) and MARKER in res.get("stdout", ""):
            print(f"PASS engine: the marker {MARKER} printed by the place came back from client-run")
        else:
            failed += 1
            print(f"FAIL engine: HTTP {code}, marker {MARKER} not found in the engine output above")
    else:
        print("SKIP engine:", tools.get("engine", {}).get("error"))

    if tools.get("v3d", {}).get("available"):
        ran += 1
        code, res = call(base, "POST", "/api/v3d/new", {"scene": "vs-test", "force": True})
        show("POST /api/v3d/new", res)
        code, res = call(base, "POST", "/api/v3d/run", {
            "scene": "vs-test", "script": "add box a size=1,1,1 at=0,0.5,0",
        })
        show("POST /api/v3d/run", res)
        if code == 200 and res.get("exit_code") == 0:
            print("PASS v3d: run exited 0 (output above is v3d's own)")
        else:
            failed += 1
            print(f"FAIL v3d: HTTP {code}, exit {res.get('exit_code')}: {res.get('error') or res.get('stderr')}")
    else:
        print("SKIP v3d:", tools.get("v3d", {}).get("error"))

    server.shutdown()
    if failed:
        return 1
    if not ran:
        print("No tool available: nothing could be proven.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
