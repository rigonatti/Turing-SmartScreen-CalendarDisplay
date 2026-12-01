# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Main loop: python -m gcal.run --config config.yaml [--dry-run] [--once]"""
from __future__ import annotations

import argparse
import logging
import signal
import time
from datetime import datetime, timedelta
from pathlib import Path

from .alerts import alert_settings, pick_alert
from .display import FileDisplay, RealDisplay
from .render import render, render_alert
from .sources import fetch_events, load_config, settings_path

log = logging.getLogger("gcal")


def _stamp(config: str) -> tuple:
    """mtimes of config.yaml and settings.json: if they change, hot-reload."""
    return tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in (Path(config), settings_path(config)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true", help="não usa a tela; grava out/dry_run.png")
    ap.add_argument("--once", action="store_true", help="desenha uma vez e sai")
    ap.add_argument("--orientation", help="fixa a orientação (ignora display.orientation e a interface web)")
    ap.add_argument("--now", help="só com --dry-run: simula o relógio, ex. '2026-12-01 16:56'")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = load_config(a.config)
    stamp = _stamp(a.config)
    dcfg = {k: v for k, v in cfg["display"].items() if k != "orientation"}
    orientation = a.orientation or cfg["display"].get("orientation", "portrait")
    disp = FileDisplay(orientation, **dcfg) if a.dry_run else RealDisplay(orientation, **dcfg)

    def derive(c: dict):
        return (0 if c["week_start"] == "monday" else 6, c.get("layout", {}), c.get("refresh", {}),
                alert_settings(c), c.get("locale", "en"))
    ws, lay, ref, alerts, locale = derive(cfg)

    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    fake = datetime.fromisoformat(a.now) if a.now and a.dry_run else None
    t0 = time.monotonic()
    events, last_fetch, last_key, flip, alert_state = [], 0.0, None, 0, {}
    try:
        while not stop:
            now = fake + timedelta(seconds=time.monotonic() - t0) if fake else datetime.now()
            new_stamp = _stamp(a.config)
            if new_stamp != stamp:                       # config.yaml / settings.json mudou (interface web)
                stamp = new_stamp
                try:
                    cfg = load_config(a.config)
                    ws, lay, ref, alerts, locale = derive(cfg)
                    if not a.orientation:
                        new_o = cfg["display"].get("orientation", "portrait")
                        if new_o != orientation:
                            orientation = new_o
                            disp.set_orientation(orientation)
                    last_fetch, last_key = 0.0, None     # refetch calendars and redraw
                    log.info("configuration reloaded")
                except Exception as exc:
                    log.error("invalid configuration, keeping the previous one: %s", exc)
            if time.monotonic() - last_fetch >= ref.get("events_minutes", 5) * 60 or not last_fetch:
                events = fetch_events(cfg, now)
                last_fetch = time.monotonic()
                log.info("%d events", len(events))
            hit = pick_alert(events, now, alerts, alert_state)
            if hit:
                flip ^= 1                         # toggle on every frame (sending takes ~2 s over the serial link)
                img = render_alert(hit[0], now, orientation, flip, locale)
                wait = alerts["blink_interval"]
                last_key = None                   # always resend while alerting
            else:
                flip = 0
                img = render(events, now.replace(second=0, microsecond=0), orientation, ws,
                             lay.get("agenda_first", True), lay.get("event_background", False), locale, lay.get("theme", "default"),
                             lay.get("show_calendar", True), lay.get("calendar_view", "month"))
                wait = 1
            key = img.tobytes()                  # only resend when something changed (the serial link is slow)
            t_send = time.monotonic()
            if key != last_key:
                disp.show(img)
                last_key = key
            wait = max(0.0, wait - (time.monotonic() - t_send)) if hit else wait
            if a.once:
                break
            end = time.monotonic() + wait
            while not stop and time.monotonic() < end:   # short steps so SIGTERM is handled promptly
                time.sleep(0.1)
    finally:
        disp.close()


if __name__ == "__main__":
    main()
