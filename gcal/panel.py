# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Status panel: reads status.json (written by pi-status-collector) and draws status pages or a one-line strip.

Modes (`status_panel.mode`): off | strip (thin bar of dots under the calendar) | rotate (status pages alternate with the
calendar). Data older than STALE_S is shown as "no data" in red, so a stuck collector never looks green."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

from .render import LAYOUT_OF, SIZES, _font, _P

MODES = ["off", "strip", "rotate"]
STALE_S = 180                   # status.json older than this = "no data"
STRIP_H = 20                    # height (px) of the strip at the bottom of the calendar screen
DEFAULTS = {"mode": "off", "file": "/DATA/AppData/pi-status-collector/data/status.json",
            "page_seconds": 10, "calendar_seconds": 40, "pin_on_problem": True}

STRINGS = {
    "en": {"pi": "Pi", "vps": "VPS", "backup": "Backup", "services": "Services", "ci": "CI", "keys": "APIs", "no_data": "No data",
           "no_data_hint": "status collector stopped", "temp": "Temperature", "cpu": "CPU", "ram": "Memory",
           "disk": "Disk", "files": "Files disk", "state": "Status", "online": "Online", "offline": "Offline",
           "latency": "Latency", "ok": "OK", "failed": "Failed", "last_ok": "Last OK", "ago_h": "{n} h ago",
           "all_up": "All {n} services up", "down": "Down", "failing": "Failing", "running": "Running", "cancelled": "Cancelled", "no_value": "—"},
    "pt-BR": {"pi": "Pi", "vps": "VPS", "backup": "Backup", "services": "Serviços", "ci": "CI", "keys": "APIs", "no_data": "Sem dados",
              "no_data_hint": "coletor de status parado", "temp": "Temperatura", "cpu": "CPU", "ram": "Memória",
              "disk": "Disco", "files": "Disco Files", "state": "Situação", "online": "No ar", "offline": "Fora do ar",
              "latency": "Latência", "ok": "OK", "failed": "Falhou", "last_ok": "Último OK", "ago_h": "há {n} h",
              "all_up": "Todos os {n} serviços no ar", "down": "Fora do ar", "failing": "Com falha", "running": "Rodando", "cancelled": "Cancelado", "no_value": "—"},
}


def panel_config(cfg: dict) -> dict:
    sp = {**DEFAULTS, **(cfg.get("status_panel") or {})}
    if sp["mode"] not in MODES:
        sp["mode"] = "off"
    return sp


def load_status(path: str, now: datetime | None = None) -> dict | None:
    """Parsed status.json, or None if missing/unreadable/stale (the screens then say "no data")."""
    try:
        d = json.loads(Path(path).read_text())
        age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(d["updated_at"])).total_seconds()
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return d if age <= STALE_S else None


def level_of(status: dict | None, key: str) -> str:
    """'ok' | 'warn' | 'bad' | 'none' (no data) for a section ('pi', 'vps', 'backup', 'services', 'ci')."""
    if status is None:
        return "bad"
    sec = status.get(key)
    return sec.get("level", "ok") if sec else "none"


def overall(status: dict | None) -> str:
    return "bad" if status is None else status.get("overall", "ok")


def page_keys(status: dict | None) -> list[str]:
    """Pages to rotate: pi, vps, backup, services (+ ci and keys when the collector reports them). One page when there is no data."""
    if status is None:
        return ["no_data"]
    return ["pi", "vps", "backup", "services"] + (["ci"] if status.get("ci") else []) + \
        (["keys"] if (status.get("keys") or {}).get("items") else [])


class Rotation:
    """Decides what the screen shows in `rotate` mode: the calendar, or one status page.

    Cycle: calendar for `calendar_seconds`, then every page for `page_seconds`. With `pin_on_problem`, while something is
    `bad` (or the data is stale) only the failing pages rotate, so the problem stays on screen until it is fixed."""

    def __init__(self, cfg: dict):
        self.cal_s, self.page_s = max(5, int(cfg["calendar_seconds"])), max(3, int(cfg["page_seconds"]))
        self.pin = bool(cfg["pin_on_problem"])

    def pick(self, t: float, status: dict | None):
        """t = monotonic seconds. Returns ("calendar", None) or ("page", key)."""
        keys = page_keys(status)
        if self.pin and (status is None or overall(status) == "bad"):
            bad = [k for k in keys if k == "no_data" or level_of(status, k) == "bad"]
            keys = bad or keys
            return "page", keys[int(t // self.page_s) % len(keys)]
        cycle = self.cal_s + len(keys) * self.page_s
        pos = t % cycle
        if pos < self.cal_s:
            return "calendar", None
        return "page", keys[int((pos - self.cal_s) // self.page_s)]


# ---- drawing ------------------------------------------------------------------------------------------------------

def _color(P, level: str):
    return {"ok": P.ok, "warn": P.warn, "bad": P.bad}.get(level, P.dim)


def _pct_level(v, warn=80, bad=90):
    return "none" if v is None else "bad" if v >= bad else "warn" if v >= warn else "ok"


def page_rows(key: str, status: dict | None, S: dict) -> tuple[list[tuple[str, str, str]], str]:
    """(rows of (label, value, level), page level) for one page."""
    nv = S["no_value"]
    if key == "no_data" or status is None:
        return [(S["no_data"], S["no_data_hint"], "bad")], "bad"
    if key == "pi":
        p = status["pi"]
        t, c, r, d, f = p.get("temp_c"), p.get("cpu_pct"), p.get("ram_pct"), p.get("disk_pct"), p.get("files_pct")
        fmt = lambda v, u: nv if v is None else f"{v:.0f} {u}"
        rows = [(S["temp"], fmt(t, "°C"), "none" if t is None else "bad" if t >= 75 else "warn" if t >= 65 else "ok"),
                (S["cpu"], fmt(c, "%"), _pct_level(c, 90, 101)), (S["ram"], fmt(r, "%"), _pct_level(r, 90, 101)),
                (S["disk"], fmt(d, "%"), _pct_level(d))]
        if f is not None:
            rows.append((S["files"], fmt(f, "%"), _pct_level(f)))
        return rows, level_of(status, "pi")
    if key == "vps":
        v = status.get("vps")
        if not v:
            return [(S["state"], nv, "none")], "none"
        lat = v.get("latency_ms")
        return [(S["state"], S["online"] if v["up"] else S["offline"], "ok" if v["up"] else "bad"),
                (S["latency"], nv if lat is None else f"{lat:.0f} ms", "warn" if lat and lat > 300 else "ok")], v["level"]
    if key == "backup":
        b = status.get("backup")
        if not b:
            return [(S["state"], nv, "none")], "none"
        age = b.get("age_h")
        rows = [(S["state"], S["ok"] if b["status"] == "ok" else S["failed"], "ok" if b["status"] == "ok" else "bad"),
                (S["last_ok"], nv if age is None else S["ago_h"].format(n=f"{age:.0f}"), b["level"])]
        rows += [(S["failing"], n, "bad") for n in b.get("down", [])[:2]]
        return rows, b["level"]
    if key == "services":
        s = status.get("services")
        if not s:
            return [(S["state"], nv, "none")], "none"
        if not s["down"]:
            return [(S["services"], S["all_up"].format(n=s["total"]), "ok")], "ok"
        return [(S["down"], n, "bad") for n in s["down"][:9]], "bad"
    if key == "ci":
        c = status.get("ci") or {}
        if "runs" in c:            # collector contract: {"level", "runs": [{"repo", "result"}]}
            shown = {"success": (S["ok"], "ok"), "failure": (S["failed"], "bad"), "running": (S["running"], "ok"),
                     "cancelled": (S["cancelled"], "warn")}
            return [(r["repo"], *shown.get(r["result"], (nv, "none"))) for r in c["runs"][:9]], \
                c.get("level", "ok")
        res = c.get("last_run", "")  # legacy single-repo shape
        return [(c.get("repo", S["ci"]), res or nv, "ok" if res == "success" else "bad" if res else "none")], \
            "ok" if res == "success" else "bad" if res else "none"
    return [], "none"


def render_page(key: str, status: dict | None, orientation: str = "landscape", locale: str = "en",
                appearance: str = "dark", index: int = 0, total: int = 1) -> Image.Image:
    """A full-screen status page (title + rows), colored by level; page dots at the bottom."""
    layout = LAYOUT_OF[orientation]
    W, H = SIZES[layout]
    S, P = STRINGS.get(locale, STRINGS["en"]), _P(appearance)
    if key == "keys" and status:
        return _render_keys(status, W, H, S, P, layout, index, total)
    rows, level = page_rows(key, status, S)
    img = Image.new("RGB", (W, H), P.bg)
    d = ImageDraw.Draw(img)
    col = _color(P, level)
    d.rectangle((0, 0, W, 6), fill=col)
    title = S["no_data"] if key == "no_data" else S.get(key, key)
    d.text((16, 28), title, font=_font(True, 22), fill=P.fg, anchor="lm")
    d.ellipse((W - 32, 21, W - 16, 37), fill=col)
    d.line((16, 48, W - 16, 48), fill=P.line)
    avail = H - 48 - 30
    rh = min(36, avail // max(1, len(rows)))
    for i, (label, value, lv) in enumerate(rows):
        y = 48 + i * rh + rh // 2
        d.text((18, y), label, font=_font(False, 14 if rh >= 30 else 12), fill=P.dim, anchor="lm")
        big = _font(True, 20 if rh >= 32 else 16 if rh >= 24 else 14)
        vc = _color(P, lv) if lv != "none" else P.fg
        while d.textlength(value, font=big) > W - 36 - (130 if layout == "landscape" else 100) and len(value) > 3:
            value = value[:-2] + "…" if not value.endswith("…") else value[:-2] + "…"
        d.text((W - 18, y), value, font=big, fill=vc, anchor="rm")
        d.line((16, y + rh // 2, W - 16, y + rh // 2), fill=P.line)
    if total > 1:
        x0 = W / 2 - (total - 1) * 9
        for i in range(total):
            d.ellipse((x0 + i * 18 - 4, H - 18, x0 + i * 18 + 4, H - 10), fill=P.fg if i == index else P.line)
    return img


def _page_dots(d, W, H, P, index, total):
    if total > 1:
        x0 = W / 2 - (total - 1) * 9
        for i in range(total):
            d.ellipse((x0 + i * 18 - 4, H - 18, x0 + i * 18 + 4, H - 10), fill=P.fg if i == index else P.line)


def _render_keys(status, W, H, S, P, layout, index, total) -> Image.Image:
    """APIs page: a grid of cells, each a status dot (green/red) plus the API's name."""
    keys = status.get("keys") or {}
    items, level = keys.get("items", []), keys.get("level", "ok")
    img = Image.new("RGB", (W, H), P.bg)
    d = ImageDraw.Draw(img)
    col = _color(P, level)
    d.rectangle((0, 0, W, 6), fill=col)
    d.text((16, 28), S["keys"], font=_font(True, 22), fill=P.fg, anchor="lm")
    d.ellipse((W - 32, 21, W - 16, 37), fill=col)
    d.line((16, 48, W - 16, 48), fill=P.line)
    cols = 2
    rows = max(1, -(-len(items) // cols))
    ch = min(44, (H - 48 - 30) // rows)
    cw = (W - 32) // cols
    f = _font(True, 18 if ch >= 36 else 15)
    for i, it in enumerate(items[:cols * 6]):
        x, y = 16 + (i % cols) * cw, 48 + (i // cols) * ch + ch // 2
        c = P.ok if it["up"] else P.bad
        d.ellipse((x + 6, y - 8, x + 22, y + 8), fill=c)
        name = it["name"]
        while d.textlength(name, font=f) > cw - 40 and len(name) > 3:
            name = name[:-2] + "…"
        d.text((x + 32, y), name, font=f, fill=P.fg if it["up"] else P.bad, anchor="lm")
    _page_dots(d, W, H, P, index, total)
    return img


def draw_strip(draw: ImageDraw.ImageDraw, W: int, y: int, status: dict | None, locale: str, P) -> None:
    """One-line strip: a colored dot per section (Pi, VPS, Backup, Services). Red 'No data' when the data is stale."""
    S = STRINGS.get(locale, STRINGS["en"])
    draw.rectangle((0, y, W, y + STRIP_H - 1), fill=P.card)
    draw.line((0, y, W, y), fill=P.line)
    f, cy = _font(False, 12), y + STRIP_H / 2 + 1
    if status is None:
        draw.ellipse((10, cy - 4, 18, cy + 4), fill=P.bad)
        draw.text((24, cy), f"{S['no_data']} · {S['no_data_hint']}", font=f, fill=P.bad, anchor="lm")
        return
    items = [("pi", S["pi"]), ("vps", S["vps"]), ("backup", S["backup"]), ("services", S["services"])]
    slot = W / len(items)
    for i, (k, label) in enumerate(items):
        lv = level_of(status, k)
        x = i * slot + 10
        draw.ellipse((x, cy - 4, x + 8, cy + 4), fill=_color(P, lv))
        text = label
        if k == "services" and status.get("services") and status["services"]["down"]:
            text = f"{label} -{len(status['services']['down'])}"
        draw.text((x + 14, cy), text, font=f, fill=P.fg if lv in ("ok", "none") else _color(P, lv), anchor="lm")
