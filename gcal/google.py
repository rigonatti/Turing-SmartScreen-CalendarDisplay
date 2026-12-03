# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Google Calendar through the official API (OAuth, read-only): full event details (titles, all calendars of an account),
for calendars whose iCal feed only exposes "Busy". Standard library only.

Flow: `python -m gcal.auth` runs a one-time browser authorization (loopback + PKCE) on a computer with a browser and writes
a token file; the Pi only needs that file (it refreshes the access token by itself)."""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .render import Event

SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_BASE = "https://www.googleapis.com/calendar/v3"

_access: dict[str, tuple[str, float]] = {}      # token file -> (access token, expiry): refreshed only when needed


class GoogleError(RuntimeError):
    pass


# ---- tiny HTTP helpers ------------------------------------------------------------------------------------------

def _request(req: urllib.request.Request, timeout: float = 20) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise GoogleError(f"HTTP {e.code} from {urllib.parse.urlparse(req.full_url).netloc}: {body}") from None


def _post_form(url: str, data: dict) -> dict:
    return _request(urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST"))


def _get_json(url: str, token: str, params: dict | None = None) -> dict:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return _request(urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"}))


# ---- authorization (run once, where a browser is available) -------------------------------------------------------

def load_client(path: str | Path) -> dict:
    """client_id / client_secret from the OAuth client JSON downloaded from Google Cloud ("Desktop app")."""
    data = json.loads(Path(path).read_text())
    c = data.get("installed") or data.get("web") or data
    if "client_id" not in c:
        raise GoogleError(f"{path} is not an OAuth client file (no client_id)")
    return {"client_id": c["client_id"], "client_secret": c.get("client_secret", "")}


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def authorize(client_file: str | Path, token_file: str | Path, opener=webbrowser.open, port: int = 0,
              timeout: float = 300) -> Path:
    """Browser authorization (loopback redirect on 127.0.0.1 + PKCE). Writes `token_file` (mode 600)."""
    client = load_client(client_file)
    verifier = _b64url(secrets.token_bytes(48))
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q or "error" in q:
                result.update({k: v[0] for k, v in q.items()})
            body = (b"<html><body style='font-family:sans-serif;padding:2em'><h2>Gcal</h2>"
                    b"<p>Authorization received. You can close this window.</p></body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    redirect = f"http://127.0.0.1:{server.server_port}"
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": _b64url(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256"})
    print("Open this address in a browser if it doesn't open by itself:\n" + url + "\n", flush=True)
    opener(url)
    deadline = time.monotonic() + timeout
    server.timeout = 1
    try:
        while "code" not in result and "error" not in result and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if "error" in result:
        raise GoogleError(f"authorization refused: {result['error']}")
    if "code" not in result:
        raise GoogleError("timed out waiting for the authorization")
    if result.get("state") != state:
        raise GoogleError("state mismatch: ignoring a response that this process did not request")
    tok = _post_form(TOKEN_URL, {"code": result["code"], "client_id": client["client_id"],
                                 "client_secret": client["client_secret"], "redirect_uri": redirect,
                                 "grant_type": "authorization_code", "code_verifier": verifier})
    if not tok.get("refresh_token"):
        raise GoogleError("Google returned no refresh token (revoke the app at myaccount.google.com/permissions and retry)")
    path = Path(token_file)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({**client, "refresh_token": tok["refresh_token"], "scope": SCOPE,
                   "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}, f, indent=2)
    os.chmod(path, 0o600)
    return path


# ---- API ----------------------------------------------------------------------------------------------------------

def access_token(token_file: str | Path) -> str:
    """A valid access token (refreshing it with the stored refresh token when it is about to expire)."""
    key = str(token_file)
    tok, exp = _access.get(key, ("", 0.0))
    if tok and time.time() < exp - 60:
        return tok
    saved = json.loads(Path(token_file).read_text())
    resp = _post_form(TOKEN_URL, {"client_id": saved["client_id"], "client_secret": saved["client_secret"],
                                  "refresh_token": saved["refresh_token"], "grant_type": "refresh_token"})
    tok = resp.get("access_token")
    if not tok:
        raise GoogleError("could not refresh the Google access token")
    _access[key] = (tok, time.time() + float(resp.get("expires_in", 3600)))
    return tok


def _when(obj: dict, tz: ZoneInfo) -> tuple[datetime, bool]:
    if "dateTime" in obj:
        dt = datetime.fromisoformat(obj["dateTime"].replace("Z", "+00:00"))
        return dt.astimezone(tz).replace(tzinfo=None), False
    d = date.fromisoformat(obj["date"])
    return datetime(d.year, d.month, d.day), True


def _calendar_ids(spec, token: str) -> list[str]:
    if spec == "all":                                         # every calendar ticked in the Google Calendar sidebar
        out, page = [], None
        while True:
            r = _get_json(f"{API_BASE}/users/me/calendarList", token,
                          {"minAccessRole": "reader", **({"pageToken": page} if page else {})})
            out += [c["id"] for c in r.get("items", []) if c.get("selected")]
            page = r.get("nextPageToken")
            if not page:
                return out
    return [spec] if isinstance(spec, str) else list(spec)


def fetch(cal_cfg: dict, start: datetime, end: datetime, tz: ZoneInfo, rules: dict, base_dir: str | Path,
          ignored) -> list[Event]:
    """Events of one configured Google account. `start`/`end` are naive local times; `ignored(comp, rules)` is the
    shared filter (title/description rules)."""
    token_file = Path(base_dir) / cal_cfg.get("token_file", f"google-token-{_slug(cal_cfg['name'])}.json")
    token = access_token(token_file)
    lo = start.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hi = end.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: list[Event] = []
    for cid in _calendar_ids(cal_cfg.get("calendars", ["primary"]), token):
        page = None
        while True:
            params = {"timeMin": lo, "timeMax": hi, "singleEvents": "true", "orderBy": "startTime", "maxResults": 250,
                      **({"pageToken": page} if page else {})}
            r = _get_json(f"{API_BASE}/calendars/{urllib.parse.quote(cid, safe='')}/events", token, params)
            for it in r.get("items", []):
                if it.get("status") == "cancelled" or "start" not in it or "end" not in it:
                    continue
                me = next((a for a in it.get("attendees", []) if a.get("self")), None)
                if me and me.get("responseStatus") == "declined":      # events you declined don't belong on the screen
                    continue
                title = (it.get("summary") or "").strip() or "(no title)"
                if ignored({"SUMMARY": title, "DESCRIPTION": it.get("description", "")}, rules):
                    continue
                s, all_day = _when(it["start"], tz)
                e, _ = _when(it["end"], tz)
                if e <= s:
                    e = s + (timedelta(days=1) if all_day else timedelta(minutes=30))
                out.append(Event(title, s, e, cal_cfg.get("color", "#4285F4"), all_day, cal_cfg.get("name", "")))
            page = r.get("nextPageToken")
            if not page:
                break
    return out


def _slug(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "account"
