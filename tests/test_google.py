# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Google Calendar source (OAuth) against a fake local Google: authorization, token refresh, paging, filters, cache."""
import json
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gcal import google
from gcal.sources import _ignored, fetch_events, load_config
from gcal.web import Store

LOG = {"refresh": 0, "events_calls": [], "auth_code": 0}
CAL_EVENTS = {
    "primary": [
        [{"summary": "Audiência Primepass", "start": {"dateTime": "2026-12-03T11:10:00-03:00"}, "end": {"dateTime": "2026-12-03T12:10:00-03:00"}},
         {"summary": "UTC event", "start": {"dateTime": "2026-12-04T15:00:00Z"}, "end": {"dateTime": "2026-12-04T16:00:00Z"}},
         {"summary": "Christmas", "start": {"date": "2026-12-25"}, "end": {"date": "2026-12-26"}},
         {"summary": "Cancelled one", "status": "cancelled", "start": {"dateTime": "2026-12-05T10:00:00-03:00"}, "end": {"dateTime": "2026-12-05T11:00:00-03:00"}},
         {"summary": "Declined one", "attendees": [{"self": True, "responseStatus": "declined"}],
          "start": {"dateTime": "2026-12-05T12:00:00-03:00"}, "end": {"dateTime": "2026-12-05T13:00:00-03:00"}},
         {"summary": "Bloquear Horário", "start": {"dateTime": "2026-12-06T09:00:00-03:00"}, "end": {"dateTime": "2026-12-06T10:00:00-03:00"}},
         {"summary": "Mirror", "description": "bloquear horario (managed by Fantastical)", "start": {"dateTime": "2026-12-06T11:00:00-03:00"}, "end": {"dateTime": "2026-12-06T12:00:00-03:00"}}],
        [{"start": {"dateTime": "2026-12-07T08:00:00-03:00"}, "end": {"dateTime": "2026-12-07T08:30:00-03:00"}}],      # page 2, no title
    ],
    "work@x": [[{"summary": "Work thing", "start": {"dateTime": "2026-12-08T10:00:00-03:00"}, "end": {"dateTime": "2026-12-08T11:00:00-03:00"}}]],
    "holidays": [[{"summary": "SHOULD NOT APPEAR", "start": {"date": "2026-12-09"}, "end": {"date": "2026-12-10"}}]],
}


class FakeGoogle(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        f = {k: v[0] for k, v in form.items()}
        if f.get("grant_type") == "refresh_token":
            if f.get("refresh_token") != "REFRESH1":
                return self._json(400, {"error": "invalid_grant"})
            LOG["refresh"] += 1
            return self._json(200, {"access_token": "AT1", "expires_in": 3600})
        if f.get("grant_type") == "authorization_code" and f.get("code") == "CODE123" and f.get("code_verifier"):
            LOG["auth_code"] += 1
            return self._json(200, {"access_token": "AT0", "refresh_token": "REFRESH1", "expires_in": 3600})
        self._json(400, {"error": "bad request"})

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if self.headers.get("Authorization") != "Bearer AT1":
            return self._json(401, {"error": "unauthorized"})
        if u.path.endswith("/users/me/calendarList"):
            return self._json(200, {"items": [{"id": "primary", "selected": True}, {"id": "holidays", "selected": False},
                                              {"id": "work@x", "selected": True}]})
        cid = urllib.parse.unquote(u.path.split("/calendars/")[1].split("/events")[0])
        LOG["events_calls"].append((cid, q))
        pages = CAL_EVENTS[cid]
        idx = int(q.get("pageToken", "0"))
        out = {"items": pages[idx]}
        if idx + 1 < len(pages):
            out["nextPageToken"] = str(idx + 1)
        self._json(200, out)


srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeGoogle)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"
google.TOKEN_URL, google.API_BASE, google.AUTH_URL = base + "/token", base + "/calendar/v3", base + "/auth"

tmp = Path(tempfile.mkdtemp())
(tmp / "google-client.json").write_text(json.dumps({"installed": {"client_id": "CID", "client_secret": "SECRET"}}))
assert google.load_client(tmp / "google-client.json") == {"client_id": "CID", "client_secret": "SECRET"}
(tmp / "flat.json").write_text(json.dumps({"client_id": "X", "client_secret": "Y"}))
assert google.load_client(tmp / "flat.json")["client_id"] == "X"
try:
    (tmp / "bad.json").write_text("{}")
    google.load_client(tmp / "bad.json")
    raise SystemExit("expected GoogleError")
except google.GoogleError:
    pass


# 1) authorization: PKCE URL, redirect with the right state, token exchange, token file mode 600
def browser(redirect_state=None):
    def opener(url):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
        assert q["scope"] == google.SCOPE and q["access_type"] == "offline" and q["code_challenge_method"] == "S256"
        assert q["client_id"] == "CID" and q["redirect_uri"].startswith("http://127.0.0.1:") and q["code_challenge"]
        target = q["redirect_uri"] + "/?" + urllib.parse.urlencode({"code": "CODE123", "state": redirect_state or q["state"]})
        threading.Thread(target=lambda: urllib.request.urlopen(target).read(), daemon=True).start()
    return opener

tok = google.authorize(tmp / "google-client.json", tmp / "google-token-me.json", opener=browser(), timeout=20)
saved = json.loads(tok.read_text())
assert saved["refresh_token"] == "REFRESH1" and saved["client_id"] == "CID" and oct(tok.stat().st_mode & 0o777) == "0o600"
assert LOG["auth_code"] == 1
try:                                                      # a response with a foreign state is rejected
    google.authorize(tmp / "google-client.json", tmp / "x.json", opener=browser("EVIL"), timeout=20)
    raise SystemExit("expected state mismatch")
except google.GoogleError as e:
    assert "state" in str(e) and not (tmp / "x.json").exists()

# 2) fetching: times in the local zone, all-day, paging, cancelled/declined/ignored, access token cached
tz = ZoneInfo("America/Sao_Paulo")
entry = {"name": "Me", "type": "google", "color": "#4285F4", "token_file": "google-token-me.json"}
rules = {"title_contains": ["Bloquear Horário"], "description_contains": ["bloquear horario"], "title_equals": []}
evs = google.fetch(entry, datetime(2026, 11, 24), datetime(2026, 12, 31), tz, rules, tmp, _ignored)
got = {(e.title, e.start.strftime("%m-%d %H:%M"), e.end.strftime("%H:%M"), e.all_day) for e in evs}
assert ("Audiência Primepass", "12-03 11:10", "12:10", False) in got                # the event the Busy feed hid
assert ("UTC event", "12-04 12:00", "13:00", False) in got                           # 15:00Z -> 12:00 São Paulo
assert ("Christmas", "12-25 00:00", "00:00", True) in got and ("(no title)", "12-07 08:00", "08:30", False) in got
assert not any(e.title in ("Cancelled one", "Declined one", "Bloquear Horário", "Mirror") for e in evs)
assert len(evs) == 4 and all(e.calendar == "Me" and e.color == "#4285F4" for e in evs)
cid, q = LOG["events_calls"][0]
assert cid == "primary" and q["singleEvents"] == "true" and q["timeMin"].endswith("Z") and q["timeMax"].endswith("Z")
assert q["timeMin"] == "2026-11-24T03:00:00Z"                                         # local midnight (-03:00) in UTC
assert [c for c, _ in LOG["events_calls"]] == ["primary", "primary"]                 # two pages
google.fetch(entry, datetime(2026, 11, 24), datetime(2026, 12, 31), tz, rules, tmp, _ignored)
assert LOG["refresh"] == 1                                                            # access token reused, not re-requested

# 3) calendars: all -> only the ones ticked in Google Calendar (the holidays one is skipped)
LOG["events_calls"].clear()
evs = google.fetch({**entry, "calendars": "all"}, datetime(2026, 11, 24), datetime(2026, 12, 31), tz, rules, tmp, _ignored)
assert {c for c, _ in LOG["events_calls"]} == {"primary", "work@x"} and any(e.title == "Work thing" for e in evs)
assert not any(e.title == "SHOULD NOT APPEAR" for e in evs)

# 4) integration with fetch_events + cache fallback (+ the Busy-only ICS calendar next to it)
(tmp / "busy.ics").write_text("BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//t//EN\nBEGIN:VEVENT\nUID:1\n"
                              "DTSTART:20261203T141000Z\nDTEND:20261203T151000Z\nSUMMARY:Busy\nEND:VEVENT\nEND:VCALENDAR\n")
cfgp = tmp / "config.yaml"
cfgp.write_text(f"""timezone: America/Sao_Paulo
week_start: monday
ignore: {{title_equals: ["Busy"], title_contains: ["Bloquear Horário"], description_contains: ["bloquear horario"]}}
calendars:
  - {{name: Me, type: google, color: "#4285F4", token_file: google-token-me.json}}
  - {{name: Public, type: ics, url: "{tmp / 'busy.ics'}", color: "#FF9500"}}
""")
cfg = load_config(cfgp)
assert cfg["_dir"] == str(tmp.resolve())
now = datetime(2026, 12, 2, 22, 0)
cache = tmp / "cache"
evs = fetch_events(cfg, now, cache)
titles = [e.title for e in evs]
assert "Audiência Primepass" in titles and "Busy" not in titles
srv.shutdown()
srv.server_close()                                                                    # Google "goes away": cache is used
evs2 = fetch_events(cfg, now, cache)
assert [e.title for e in evs2] == titles

# 5) the settings page keeps Google accounts intact (even on rename) and can test them
srv2 = ThreadingHTTPServer(("127.0.0.1", 0), FakeGoogle)
threading.Thread(target=srv2.serve_forever, daemon=True).start()
google.TOKEN_URL, google.API_BASE = f"http://127.0.0.1:{srv2.server_port}/token", f"http://127.0.0.1:{srv2.server_port}/calendar/v3"
google._access.clear()
store = Store(str(cfgp))
v = store.view()
me = next(c for c in v["calendars"] if c["name"] == "Me")
assert me["type"] == "google" and me["url_masked"] == "" and next(c for c in v["calendars"] if c["name"] == "Public")["type"] == "ics"
t = store.test_url("", me["id"])
assert t["ok"] and t["count"] >= 4, t
body = {"calendars": [{"id": me["id"], "name": "Personal", "color": "#00ff00", "url": ""},
                      {"id": next(c["id"] for c in v["calendars"] if c["name"] == "Public"), "name": "Public", "color": "#ff9500", "url": ""}],
        "orientation": "portrait", "alerts": {"enabled": True, "minutes_before": 5, "flash_seconds": 3}}
store.save(body)
c2 = load_config(cfgp)["calendars"]
mine = next(c for c in c2 if c["name"] == "Personal")
assert mine["type"] == "google" and mine["token_file"] == "google-token-me.json" and mine["color"] == "#00ff00" and "url" not in mine
assert next(c for c in c2 if c["name"] == "Public")["type"] == "ics"
srv2.shutdown()
print("ok")
