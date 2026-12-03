# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Settings web page (stdlib only, no dependencies): python -m gcal.web --config config.yaml [--port 8080]

Saves the choices to settings.json (next to config.yaml); the gcal service reloads it by itself.
Secrets: ICS URLs are never sent back in full to the browser (they are masked)."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
import os
import re
import tempfile
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from .panel import MODES as PANEL_MODES, DEFAULTS as PANEL_DEFAULTS, load_status, panel_config
from .render import APPEARANCES, CALENDAR_VIEWS, LAYOUT_OF, LOCALES, THEMES, render
from . import google
from .sources import _cache_file, _fetch_ics, _ignored, _load, load_config, parse_ics, settings_path
from .system import collect

STATIC = Path(__file__).resolve().parent / "static"
ORIENTATIONS = list(LAYOUT_OF)
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


MSG = {  # API error messages: the language comes from the X-Lang header (default: English)
    "name_len": ("each calendar needs a name (up to 40 characters)", "cada calendário precisa de um nome (até 40 caracteres)"),
    "bad_color": ("invalid color in '{name}'", "cor inválida em '{name}'"),
    "need_url": ("enter the URL for calendar '{name}'", "informe a URL do calendário '{name}'"),
    "dup_name": ("two calendars have the same name", "há dois calendários com o mesmo nome"),
    "bad_locale": ("invalid screen language", "idioma da tela inválido"),
    "bad_theme": ("invalid event list theme", "tema da lista inválido"),
    "bad_view": ("invalid calendar view", "visão do calendário inválida"),
    "second_vs_now": ("the second flash can't be used when the first flash is \"at event time\"", "o segundo flash não pode ser usado quando o primeiro é \"na hora do evento\""),
    "bad_appearance": ("invalid appearance", "aparência inválida"),
    "bad_mode": ("invalid display mode", "modo de visualização inválido"),
    "bad_panel": ("invalid status panel mode", "modo do painel de status inválido"),
    "bad_panel_secs": ("status panel times: page 3 to 120 s, calendar 5 to 600 s", "tempos do painel de status: página 3 a 120 s, calendário 5 a 600 s"),
    "bad_times": ("invalid flash times", "tempos do flash inválidos"),
    "bad_minutes": ("flash lead time: 0 to 1440 minutes", "antecedência do flash: 0 a 1440 minutos"),
    "bad_seconds": ("flash duration: 1 to 120 seconds", "duração do flash: 1 a 120 segundos"),
    "bad_url": ("the URL must start with https:// or webcal://", "a URL deve começar com https:// ou webcal://"),
    "need_url2": ("enter the URL", "informe a URL"),
    "ctype": ("Content-Type must be application/json", "Content-Type deve ser application/json"),
    "too_big": ("request too large", "requisição grande demais"),
    "bad_json": ("invalid JSON", "JSON inválido"),
    "not_found": ("not found", "não encontrado"),
}


class ValidationError(ValueError):
    def __init__(self, code: str, **kw):
        super().__init__(code)
        self.code, self.kw = code, kw

    def text(self, lang: str = "en") -> str:
        en, pt = MSG[self.code]
        return (pt if lang.lower().startswith("pt") else en).format(**self.kw)


def cal_id(cal: dict) -> str:
    return hashlib.sha1(f"{cal.get('name', '')}|{cal.get('url', '')}".encode()).hexdigest()[:10]


def mask_url(url: str) -> str:
    """hide the secret token of the URL, keep the rest so the calendar stays identifiable."""
    return re.sub(r"[A-Za-z0-9_-]{16,}", "••••", urllib.parse.unquote(url))


def check_url(url: str) -> str:
    if not re.match(r"^(https://|webcal://)[^\s]+$", url):
        raise ValidationError("bad_url")
    return url


class Store:
    def __init__(self, config_path: str):
        self.config_path = config_path

    # ---- leitura ----
    def view(self) -> dict:
        cfg = load_config(self.config_path)
        a = cfg.get("alerts") or {}
        mins = a.get("minutes_before", 5)
        mins = mins[0] if isinstance(mins, list) and mins else mins
        return {
            "calendars": [{"id": cal_id(c), "name": c["name"], "color": c.get("color", "#4285F4"),
                           "type": c.get("type", "ics"), "url_masked": mask_url(c.get("url", ""))} for c in cfg["calendars"]],
            "orientation": cfg["display"].get("orientation", "portrait"),
            "locale": cfg.get("locale", "en"),
            "theme": cfg.get("layout", {}).get("theme", "default"),
            "show_calendar": cfg.get("layout", {}).get("show_calendar", True),
            "calendar_view": cfg.get("layout", {}).get("calendar_view", "month"),
            "appearance": cfg.get("layout", {}).get("appearance", "dark"),
            "status_bar": bool(cfg.get("layout", {}).get("status_bar", True)),
            "agenda_first": cfg.get("layout", {}).get("agenda_first", True),
            "event_background": cfg.get("layout", {}).get("event_background", False),
            "status_panel": {k: panel_config(cfg)[k] for k in ("mode", "page_seconds", "calendar_seconds", "pin_on_problem")},
            "alerts": {"enabled": a.get("enabled", True), "minutes_before": int(mins),
                       "second_flash": bool(a.get("second_flash", False)) and int(mins) != 0,
                       "flash_seconds": a.get("flash_seconds", 3)},
        }

    # ---- escrita ----
    def save(self, p: dict) -> dict:
        cfg = load_config(self.config_path)
        existing = {cal_id(c): c for c in cfg["calendars"]}
        cals = []
        for item in p.get("calendars", []):
            name = str(item.get("name", "")).strip()
            if not name or len(name) > 40:
                raise ValidationError("name_len")
            color = str(item.get("color", "#4285F4"))
            if not COLOR_RE.match(color):
                raise ValidationError("bad_color", name=name)
            old = existing.get(item.get("id") or "")
            if old and old.get("type") == "google":        # Google (OAuth) accounts: only name and color are editable here
                keep = old.get("token_file", f"google-token-{google._slug(old['name'])}.json")   # survives a rename
                cals.append({**old, "name": name, "color": color, "token_file": keep})
                continue
            url = str(item.get("url") or "").strip()
            if url:
                check_url(url)
            elif old:
                url = old["url"]                       # campo vazio = manter a URL atual
            else:
                raise ValidationError("need_url", name=name)
            cals.append({**(old or {}), "name": name, "type": "ics", "url": url, "color": color})
        if len({c["name"] for c in cals}) != len(cals):
            raise ValidationError("dup_name")
        o = p.get("orientation")
        if o not in ORIENTATIONS:
            raise ValidationError("bad_mode")
        appearance = p.get("appearance", "dark")
        if appearance not in APPEARANCES:
            raise ValidationError("bad_appearance")
        view = p.get("calendar_view", "month")
        if view not in CALENDAR_VIEWS:
            raise ValidationError("bad_view")
        theme = p.get("theme", "default")
        if theme not in THEMES:
            raise ValidationError("bad_theme")
        loc = p.get("locale", "en")
        if loc not in LOCALES:
            raise ValidationError("bad_locale")
        al = p.get("alerts", {})
        try:
            mins, flash = int(al.get("minutes_before")), float(al.get("flash_seconds"))
        except (TypeError, ValueError):
            raise ValidationError("bad_times") from None
        if not 0 <= mins <= 1440:
            raise ValidationError("bad_minutes")
        if not 1 <= flash <= 120:
            raise ValidationError("bad_seconds")
        second = bool(al.get("second_flash", False))
        if second and mins == 0:
            raise ValidationError("second_vs_now")
        sp = p.get("status_panel") or {}
        mode = sp.get("mode", PANEL_DEFAULTS["mode"])
        if mode not in PANEL_MODES:
            raise ValidationError("bad_panel")
        try:
            page_s, cal_s = int(sp.get("page_seconds", PANEL_DEFAULTS["page_seconds"])), int(sp.get("calendar_seconds", PANEL_DEFAULTS["calendar_seconds"]))
        except (TypeError, ValueError):
            raise ValidationError("bad_panel_secs") from None
        if not (3 <= page_s <= 120 and 5 <= cal_s <= 600):
            raise ValidationError("bad_panel_secs")
        out = {
            "calendars": cals,
            "display": {"orientation": o},
            "locale": loc,
            "layout": {"theme": theme, "appearance": appearance, "status_bar": bool(p.get("status_bar", True)),
                       "show_calendar": bool(p.get("show_calendar", True)), "calendar_view": view,
                       "agenda_first": bool(p.get("agenda_first", True)),
                       "event_background": bool(p.get("event_background", False))},
            "alerts": {"enabled": bool(al.get("enabled", True)), "minutes_before": mins, "second_flash": second,
                       "flash_seconds": int(flash) if flash == int(flash) else flash},
            "status_panel": {"mode": mode, "page_seconds": page_s, "calendar_seconds": cal_s,
                             "pin_on_problem": bool(sp.get("pin_on_problem", True))},
        }
        sp = settings_path(self.config_path)
        fd, tmp = tempfile.mkstemp(dir=sp.parent, prefix=".settings-")
        with os.fdopen(fd, "w") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        os.chmod(tmp, 0o600)
        os.replace(tmp, sp)                            # atomic: the service never reads a half-written file
        return self.view()

    # ---- ferramentas ----
    def test_url(self, url: str, cal: str | None) -> dict:
        cfg = load_config(self.config_path)
        old = {cal_id(c): c for c in cfg["calendars"]}.get(cal or "")
        if not url and old and old.get("type") == "google":       # a real API call: shows what the account returns
            now = datetime.now()
            try:
                evs = google.fetch(old, now - timedelta(days=1), now + timedelta(days=30), ZoneInfo(cfg["timezone"]),
                                   cfg.get("ignore") or {}, cfg["_dir"], _ignored)
            except Exception as exc:
                return {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]}
            return {"ok": True, "count": len(evs)}
        if not url:
            if not old:
                raise ValidationError("need_url2")
            url = old["url"]
        check_url(url)
        tz = ZoneInfo(cfg["timezone"])
        now = datetime.now()
        try:
            evs = parse_ics(_fetch_ics(url, timeout=15), {"name": "teste"}, now - timedelta(days=1),
                            now + timedelta(days=30), tz, cfg.get("ignore"))
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]}
        return {"ok": True, "count": len(evs)}

    def preview(self, q: dict) -> bytes:
        cfg = load_config(self.config_path)
        cache = Path(self.config_path).resolve().parent / "cache"
        events = []
        for c in cfg["calendars"]:
            f = _cache_file(cache, c["name"])
            if f.exists():
                events += _load(json.loads(f.read_text()))
        v = self.view()
        o = q.get("orientation", [v["orientation"]])[0]
        if o not in ORIENTATIONS:
            o = v["orientation"]
        flag = lambda k, d: q[k][0] == "1" if k in q else d
        pick = lambda k, allowed: q[k][0] if k in q and q[k][0] in allowed else v[k]
        status_bar = flag("status_bar", v["status_bar"])
        mode = q["panel"][0] if q.get("panel", [""])[0] in PANEL_MODES else v["status_panel"]["mode"]
        if mode in ("strip", "rotate"):
            pcfg = panel_config(cfg)
            pstatus = load_status(pcfg["file"])
        if mode == "rotate":                                  # preview of the status pages: the first page
            from .panel import page_keys, render_page
            keys = page_keys(pstatus)
            img = render_page(keys[0], pstatus, o, q.get("locale", [v["locale"]])[0] if q.get("locale", [v["locale"]])[0] in LOCALES else v["locale"],
                              pick("appearance", APPEARANCES), 0, len(keys))
            buf = io.BytesIO()
            img.save(buf, "PNG")
            return buf.getvalue()
        img = render(sorted(events, key=lambda e: e.start), datetime.now(), o,
                     0 if cfg["week_start"] == "monday" else 6,
                     flag("agenda_first", v["agenda_first"]), flag("event_background", v["event_background"]),
                     q.get("locale", [v["locale"]])[0] if q.get("locale", [v["locale"]])[0] in LOCALES else v["locale"],
                     q.get("theme", [v["theme"]])[0] if q.get("theme", [v["theme"]])[0] in THEMES else v["theme"],
                     flag("show_calendar", v["show_calendar"]),
                     q.get("calendar_view", [v["calendar_view"]])[0] if q.get("calendar_view", [v["calendar_view"]])[0] in CALENDAR_VIEWS else v["calendar_view"],
                     pick("appearance", APPEARANCES), status_bar, collect(check_internet=False) if status_bar else None,
                     strip=(mode == "strip"), panel_status=pstatus if mode == "strip" else None)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return buf.getvalue()


def make_handler(store: Store, password: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "gcal-web"

        def log_message(self, *a):          # silent (URLs never reach the log)
            pass

        def _authed(self) -> bool:
            if not password:
                return True
            import base64
            h = self.headers.get("Authorization", "")
            try:
                given = base64.b64decode(h.split(" ", 1)[1]).decode().split(":", 1)[1]
            except Exception:
                given = ""
            if hmac.compare_digest(given.encode(), password.encode()):
                return True
            n = int(self.headers.get("Content-Length") or 0)
            if 0 < n <= 64_000:
                self.rfile.read(n)                      # drain the body so the client doesn't get a reset
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Gcal"')
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            return False

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def _body(self) -> dict:
            if "application/json" not in self.headers.get("Content-Type", ""):
                raise ValidationError("ctype")
            n = int(self.headers.get("Content-Length", 0))
            if n > 64_000:
                raise ValidationError("too_big")
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            if not self._authed():
                return
            u = urllib.parse.urlparse(self.path)
            if u.path == "/":
                self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif u.path == "/api/settings":
                self._json(200, store.view())
            elif u.path == "/preview.png":
                self._send(200, store.preview(urllib.parse.parse_qs(u.query)), "image/png")
            else:
                self._json(404, {"error": ValidationError("not_found").text(self.headers.get("X-Lang", "en"))})

        def _write(self, fn):
            if not self._authed():
                return
            try:
                self._json(200, fn(self._body()))
            except ValidationError as e:
                self._json(400, {"error": e.text(self.headers.get("X-Lang", "en"))})
            except json.JSONDecodeError:
                self._json(400, {"error": ValidationError("bad_json").text(self.headers.get("X-Lang", "en"))})

        def do_PUT(self):
            if self.path == "/api/settings":
                self._write(store.save)
            else:
                self._json(404, {"error": ValidationError("not_found").text(self.headers.get("X-Lang", "en"))})

        def do_POST(self):
            if self.path == "/api/test-url":
                self._write(lambda b: store.test_url(str(b.get("url", "")).strip(), b.get("id")))
            else:
                self._json(404, {"error": ValidationError("not_found").text(self.headers.get("X-Lang", "en"))})
    return Handler


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    a = ap.parse_args()
    web = load_config(a.config).get("web") or {}
    host, port = a.host or web.get("host", "0.0.0.0"), a.port or web.get("port", 8080)
    password = str(web.get("password") or "")
    if not password:
        print("WARNING: web.password is empty - anyone on the network can edit the configuration.")
    print(f"Settings page at http://{host}:{port}")
    ThreadingHTTPServer((host, port), make_handler(Store(a.config), password)).serve_forever()


if __name__ == "__main__":
    main()
