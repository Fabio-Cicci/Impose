"""Lanciatore desktop senza GUI: backend SQLite reale, worker, canale locale con token, sola lettura."""
import http.cookiejar
import json
import os
import urllib.error
import urllib.request

from app import desktop

port, token = desktop.start_backend()
base = f"http://127.0.0.1:{port}"
jar = http.cookiejar.CookieJar()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), _NoRedirect)


def call(method, path, body=None):
    headers = {"X-Requested-With": "vdp", "Content-Type": "application/json"}
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None,
                                 headers, method=method)
    try:
        with opener.open(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


assert call("GET", "/desk/enter?t=sbagliato")[0] == 403
assert call("GET", "/api/desktop/license")[0] == 403                       # senza cookie: negato
status, _ = call("GET", f"/desk/enter?t={token}")
assert status == 303 and any(c.name == "vdp_desk" for c in jar), status    # cookie del canale locale
s, body = call("GET", "/api/desktop/license")
assert s == 200 and json.loads(body) == {"state": "trial", "days_left": 10}, body   # prova offline al primo avvio
assert json.loads(call("GET", "/api/desktop/setup")[1])["needed"] is True
s, body = call("POST", "/api/desktop/setup", {"email": "smoke@test.local", "password": "password-lunga-1",
                                              "company": "Smoke"})
assert s == 200, body                                                      # primo avvio senza licenza
assert call("POST", "/api/desktop/setup", {"email": "b@test.local", "password": "password-lunga-1"})[0] == 409
s, body = call("GET", "/api/me")
assert s == 200 and json.loads(body)["role"] == "owner", body              # SQLite + cliente creato
s, body = call("POST", "/api/jobs", {"input_id": "x"})
assert s != 402, (s, body)                                                 # in prova si scrive
from app import desktop_license as dl                                      # prova scaduta da 1 giorno
dl._write({"start": int(__import__("time").time()) - 11 * 86400, "seen": int(__import__("time").time())},
          dl.data_dir() / "trial.json")
assert json.loads(call("GET", "/api/desktop/license")[1])["state"] == "expired"
s, body = call("POST", "/api/jobs", {"input_id": "x"})
assert s == 402, (s, body)                                                 # sola lettura dopo la prova
print("Desktop smoke OK")
os._exit(0)
