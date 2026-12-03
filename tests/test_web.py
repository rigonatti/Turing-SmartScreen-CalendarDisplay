# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
import base64, json, sys, tempfile, threading, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gcal.sources import load_config, settings_path
from gcal.web import Store, make_handler

SECRET = "https://calendar.google.com/calendar/ical/a%40b.com/private-0123456789abcdef0123456789abcdef/basic.ics"
tmp = Path(tempfile.mkdtemp())
cfgp = tmp / "config.yaml"
cfgp.write_text(f"""display: {{orientation: portrait, com_port: AUTO}}
timezone: America/Sao_Paulo
week_start: monday
calendars:
  - {{name: Work, type: ics, url: "{SECRET}", color: "#4285F4"}}
""")
srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(Store(str(cfgp)), "s3nha"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
AUTH = {"Authorization": "Basic " + base64.b64encode(b"admin:s3nha").decode()}


def call(method, path, body=None, auth=True, ctype="application/json"):
    h = dict(AUTH) if auth else {}
    if body is not None:
        h["Content-Type"] = ctype
    req = urllib.request.Request(base + path, method=method, headers=h,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


# authentication
assert call("GET", "/api/settings", auth=False)[0] == 401
st, raw = call("GET", "/api/settings")
v = json.loads(raw)
assert st == 200 and v["calendars"][0]["name"] == "Work"
assert "0123456789abcdef0123456789abcdef" not in raw.decode()          # the token never leaves the server
assert "••••" in v["calendars"][0]["url_masked"]
assert call("GET", "/")[0] == 200 and call("GET", "/preview.png?orientation=landscape")[1][:4] == b"\x89PNG"

# salvar: manter URL (campo vazio), adicionar, mudar modo/template/flash
cid = v["calendars"][0]["id"]
body = {"calendars": [{"id": cid, "name": "Work", "color": "#00ff00", "url": ""},
                      {"id": None, "name": "Home", "color": "#ff9500", "url": "webcal://x.example/cal.ics"}],
        "orientation": "reverse_landscape", "locale": "pt-BR", "theme": "rigonatti", "show_calendar": False, "calendar_view": "week", "appearance": "light", "status_bar": True, "agenda_first": False, "event_background": True,
        "alerts": {"enabled": True, "minutes_before": 5, "second_flash": True, "flash_seconds": 5}}
st, raw = call("PUT", "/api/settings", body)
assert st == 200, raw
cfg = load_config(cfgp)
assert cfg["calendars"][0]["url"] == SECRET and cfg["calendars"][0]["color"] == "#00ff00"
assert cfg["calendars"][1]["url"] == "webcal://x.example/cal.ics"
assert cfg["display"]["orientation"] == "reverse_landscape" and cfg["display"]["com_port"] == "AUTO"  # yaml keys preserved
assert cfg["locale"] == "pt-BR" and v["locale"] == "en"                      # default: English
assert v["theme"] == "default" and v["show_calendar"] is True
assert v["calendar_view"] == "month"
assert v["appearance"] == "dark" and v["status_bar"] is True                   # defaults: dark, status bar ON (since v1.2.0)
assert cfg["layout"] == {"theme": "rigonatti", "appearance": "light", "status_bar": True, "show_calendar": False,
                         "calendar_view": "week", "agenda_first": False, "event_background": True}
assert cfg["alerts"] == {"enabled": True, "minutes_before": 5, "second_flash": True, "flash_seconds": 5}
assert v["alerts"]["second_flash"] is False                                  # default: off
assert oct(settings_path(cfgp).stat().st_mode & 0o777) == "0o600"
assert "SECRET" not in cfgp.read_text() and cfgp.read_text().count(SECRET) == 1      # config.yaml intacto

# atualizar URL + remover
v = json.loads(call("GET", "/api/settings")[1])
nid = v["calendars"][1]["id"]
body["calendars"] = [{"id": nid, "name": "Home", "color": "#ff9500", "url": "https://calendar.google.com/new.ics"}]
assert call("PUT", "/api/settings", body)[0] == 200
cals = load_config(cfgp)["calendars"]
assert [c["name"] for c in cals] == ["Home"] and cals[0]["url"].endswith("/new.ics")

# validation
def bad(**kw):
    b = json.loads(json.dumps(body)); b.update(kw)
    st, raw = call("PUT", "/api/settings", b)
    assert st == 400, (kw, st, raw)
bad(orientation="diagonal")
bad(locale="fr")
bad(theme="neon")
bad(appearance="blue")
bad(alerts={"enabled": True, "minutes_before": 0, "second_flash": True, "flash_seconds": 3})   # second flash vs "at event time"
bad(calendar_view="year")
bad(alerts={"enabled": True, "minutes_before": -1, "flash_seconds": 3})
bad(alerts={"enabled": True, "minutes_before": 5, "flash_seconds": 0})
bad(alerts={"enabled": True, "minutes_before": "abc", "flash_seconds": 3})
bad(calendars=[{"id": None, "name": "X", "color": "#12345", "url": "https://a.b/c.ics"}])
bad(calendars=[{"id": None, "name": "X", "color": "#123456", "url": "file:///etc/passwd"}])
bad(calendars=[{"id": None, "name": "", "color": "#123456", "url": "https://a.b/c.ics"}])
bad(calendars=[{"id": None, "name": "X", "color": "#123456", "url": ""}])
bad(calendars=[{"id": None, "name": "X", "color": "#123456", "url": "https://a.b/c.ics"}] * 2)
assert call("PUT", "/api/settings", body, ctype="text/plain")[0] == 400           # exige JSON
assert call("POST", "/api/test-url", {"url": "ftp://x"})[0] == 400
assert call("PUT", "/api/settings", body, auth=False)[0] == 401
req = urllib.request.Request(base + "/api/settings", method="PUT", headers={**AUTH, "Content-Type": "application/json", "X-Lang": "pt-BR"},
                             data=json.dumps({**body, "orientation": "x"}).encode())
try:
    urllib.request.urlopen(req)
except urllib.error.HTTPError as e:
    assert "inválido" in json.loads(e.read())["error"]                      # erro localizado
assert call("GET", "/preview.png?locale=pt-BR&theme=rigonatti&show_calendar=0&calendar_view=week&appearance=light&status_bar=1")[1][:4] == b"\x89PNG"
# status panel (strip / rotate), validated and saved by the page
v = json.loads(call("GET", "/api/settings")[1])
assert v["status_panel"] == {"mode": "off", "page_seconds": 10, "calendar_seconds": 40, "pin_on_problem": True}   # defaults
sp_body = {**body, "status_panel": {"mode": "rotate", "page_seconds": 8, "calendar_seconds": 30, "pin_on_problem": False}}
assert call("PUT", "/api/settings", sp_body)[0] == 200
assert load_config(cfgp)["status_panel"] == {"mode": "rotate", "page_seconds": 8, "calendar_seconds": 30, "pin_on_problem": False}
assert json.loads(call("GET", "/api/settings")[1])["status_panel"]["mode"] == "rotate"
assert call("PUT", "/api/settings", {**body, "status_panel": {"mode": "strip"}})[0] == 200      # times fall back to defaults
for bad_sp in ({"mode": "nope"}, {"mode": "rotate", "page_seconds": 1}, {"mode": "rotate", "calendar_seconds": 9999},
               {"mode": "rotate", "page_seconds": "x"}):
    assert call("PUT", "/api/settings", {**body, "status_panel": bad_sp})[0] == 400, bad_sp
for m in ("off", "strip", "rotate"):
    assert call("GET", f"/preview.png?orientation=landscape&panel={m}")[1][:4] == b"\x89PNG", m
print("ok")
