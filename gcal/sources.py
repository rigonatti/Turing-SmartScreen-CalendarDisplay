# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Calendar sources: ICS feeds, multiple accounts, JSON cache."""
from __future__ import annotations

import json
import logging
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events
import yaml

from .render import Event

log = logging.getLogger("gcal")


def settings_path(config_path: str | Path) -> Path:
    """settings.json (managed by the web page) sits next to config.yaml and overrides its keys."""
    return Path(config_path).with_name("settings.json")


def load_config(path: str | Path) -> dict:
    cfg = yaml.safe_load(Path(path).read_text()) or {}
    sp = settings_path(path)
    if sp.exists():
        for k, v in json.loads(sp.read_text()).items():
            cfg[k] = {**cfg[k], **v} if isinstance(v, dict) and isinstance(cfg.get(k), dict) else v
    cfg["_dir"] = str(Path(path).resolve().parent)          # token files etc. are looked up next to the config
    cfg.setdefault("timezone", "America/Sao_Paulo")
    cfg.setdefault("week_start", "monday")
    cfg.setdefault("display", {})
    cfg.setdefault("calendars", [])
    return cfg


def _fetch_ics(url: str, timeout: int = 20) -> bytes:
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if url.startswith(("/", "./")):          # arquivo local (testes)
        return Path(url).read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "gcal-turing/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _to_local(value, tz: ZoneInfo) -> tuple[datetime, bool]:
    """iCal date/datetime -> naive datetime in the local time zone."""
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(tz).replace(tzinfo=None)
        return value, False
    return datetime(value.year, value.month, value.day), True


def _norm(text: str) -> str:
    """lowercase, accent-free, collapsed spaces: 'Block  Time' == 'block time'."""
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


def _ignored(comp, ignore: dict) -> bool:
    desc = _norm(str(comp.get("DESCRIPTION", "")))
    title = _norm(str(comp.get("SUMMARY", "")))
    return (any(_norm(x) in desc for x in ignore.get("description_contains", []))
            or any(_norm(x) in title for x in ignore.get("title_contains", []))
            or any(_norm(x) == title for x in ignore.get("title_equals", [])))


def parse_ics(data: bytes, cal_cfg: dict, start: datetime, end: datetime, tz: ZoneInfo,
              ignore: dict | None = None) -> list[Event]:
    cal = icalendar.Calendar.from_ical(data)
    ignore = ignore or {}
    out: list[Event] = []
    for comp in recurring_ical_events.of(cal).between(start, end):
        if str(comp.get("STATUS", "")).upper() == "CANCELLED":
            continue
        if _ignored(comp, ignore):
            continue
        s, all_day = _to_local(comp.start, tz)
        e, _ = _to_local(comp.end, tz)
        if e <= s:
            e = s + (timedelta(days=1) if all_day else timedelta(minutes=30))
        title = str(comp.get("SUMMARY", "(no title)")).strip() or "(no title)"
        out.append(Event(title, s, e, cal_cfg.get("color", "#4285F4"), all_day, cal_cfg.get("name", "")))
    return out


def _cache_file(cache_dir: Path, name: str) -> Path:
    safe = "".join(c if c.isalnum() else "_" for c in name)
    return cache_dir / f"{safe}.json"


def _dump(events: list[Event]) -> list[dict]:
    return [{"title": e.title, "start": e.start.isoformat(), "end": e.end.isoformat(),
             "color": e.color, "all_day": e.all_day, "calendar": e.calendar} for e in events]


def _load(items: list[dict]) -> list[Event]:
    return [Event(i["title"], datetime.fromisoformat(i["start"]), datetime.fromisoformat(i["end"]),
                  i["color"], i["all_day"], i.get("calendar", "")) for i in items]


def fetch_events(cfg: dict, now: datetime, cache_dir: str | Path = "cache") -> list[Event]:
    """Fetch every calendar; if one fails, use its last cached copy."""
    tz = ZoneInfo(cfg["timezone"])
    start = datetime(now.year, now.month, 1) - timedelta(days=7)
    end = now + timedelta(days=60)
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    events: list[Event] = []
    for cal_cfg in cfg["calendars"]:
        name = cal_cfg["name"]
        cf = _cache_file(cache_dir, name)
        try:
            kind = cal_cfg.get("type", "ics")
            if kind not in ("ics", "google"):
                raise NotImplementedError(f"type {kind} not supported yet")
            rules = {k: cfg.get("ignore", {}).get(k, []) + cal_cfg.get("ignore", {}).get(k, [])
                     for k in ("description_contains", "title_contains", "title_equals")}
            if kind == "google":                         # Google Calendar API (OAuth): full titles, several calendars
                from . import google
                evs = google.fetch(cal_cfg, start, end, tz, rules, cfg.get("_dir", "."), _ignored)
            else:
                evs = parse_ics(_fetch_ics(cal_cfg["url"]), cal_cfg, start, end, tz, rules)
            cf.write_text(json.dumps(_dump(evs), ensure_ascii=False))
        except Exception as exc:  # network down, invalid URL, etc.
            log.warning("calendar %s failed (%s: %s); using cache", name, type(exc).__name__, exc)
            evs = _load(json.loads(cf.read_text())) if cf.exists() else []
        events.extend(evs)
    # calendars synced across accounts produce the same event several times
    seen: set = set()
    unique = []
    for e in sorted(events, key=lambda e: (e.start, e.title)):
        k = (_norm(e.title), e.start, e.end)
        if k not in seen:
            seen.add(k)
            unique.append(e)
    return unique
