# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Main loop: python -m gcal.run --config config.yaml [--dry-run] [--once]"""
from __future__ import annotations

import argparse
import json
import logging
import signal
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from .alerts import alert_settings, pick_alert
from .display import FileDisplay, RealDisplay
from .lights import Lights
from .panel import Rotation, load_status, panel_config, render_page, page_keys
from .render import render, render_alert, render_clock
from .sources import fetch_events, load_config, settings_path
from .system import StatusMonitor

log = logging.getLogger("gcal")


def _stamp(config: str) -> tuple:
    """mtimes of config.yaml and settings.json: if they change, hot-reload."""
    return tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in (Path(config), settings_path(config)))


class Feed:
    """Downloads the calendars in a background thread, so a slow network never stalls the clock on the screen."""

    def __init__(self, cfg: dict, interval: float, clock=datetime.now):
        self.cfg, self.interval, self.clock = cfg, interval, clock
        self.events: list = []
        self.version = 0
        self._wake, self._stop = threading.Event(), threading.Event()
        self._thread = threading.Thread(target=self._run, name="gcal-feed", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.events = fetch_events(self.cfg, self.clock())
                self.version += 1
                log.info("%d events", len(self.events))
            except Exception as exc:                       # never kill the thread
                log.error("calendar download failed: %s", exc)
            self._wake.wait(self.interval)
            self._wake.clear()

    def refresh(self, cfg: dict, interval: float) -> None:
        self.cfg, self.interval = cfg, interval
        self._wake.set()                                   # fetch again right away

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true", help="don't use the screen; write out/dry_run.png")
    ap.add_argument("--once", action="store_true", help="draw once and exit")
    ap.add_argument("--orientation", help="pin the orientation (ignores display.orientation and the settings page)")
    ap.add_argument("--now", help="--dry-run only: simulate the clock, e.g. '2026-12-01 16:56'")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = load_config(a.config)
    stamp = _stamp(a.config)
    dcfg = {k: v for k, v in cfg["display"].items() if k != "orientation"}
    orientation = a.orientation or cfg["display"].get("orientation", "portrait")
    disp = FileDisplay(orientation, **dcfg) if a.dry_run else RealDisplay(orientation, **dcfg)

    def derive(c: dict):
        return (0 if c["week_start"] == "monday" else 6, c.get("layout", {}), c.get("refresh", {}),
                alert_settings(c), c.get("locale", "en"), panel_config(c))
    ws, lay, ref, alerts, locale, pcfg = derive(cfg)
    rotation = Rotation(pcfg)
    lights = Lights(cfg)
    pstatus, pstatus_at = None, -1e9

    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    fake = datetime.fromisoformat(a.now) if a.now and a.dry_run else None
    t0 = time.monotonic()
    clock = (lambda: fake + timedelta(seconds=time.monotonic() - t0)) if fake else datetime.now
    interval = lambda: ref.get("events_minutes", 5) * 60
    feed = None if a.once else Feed(cfg, interval(), clock)
    monitor = None
    events: list = []
    last_key = last_sig = last_clock = None
    cfg_version = flip = 0
    alert_state: dict = {}
    alert_on = False
    try:
        while not stop:
            now = clock()
            new_stamp = _stamp(a.config)
            if new_stamp != stamp:                       # config.yaml / settings.json changed (settings page)
                stamp = new_stamp
                try:
                    cfg = load_config(a.config)
                    ws, lay, ref, alerts, locale, pcfg = derive(cfg)
                    rotation = Rotation(pcfg)
                    lights.configure(cfg)
                    if not a.orientation:
                        new_o = cfg["display"].get("orientation", "portrait")
                        if new_o != orientation:
                            orientation = new_o
                            disp.set_orientation(orientation)
                    cfg_version += 1
                    last_key = last_sig = last_clock = None          # redraw everything
                    if feed:
                        feed.refresh(cfg, interval())                # refetch calendars
                    log.info("configuration reloaded")
                except Exception as exc:
                    log.error("invalid configuration, keeping the previous one: %s", exc)
            if feed:
                events = feed.events
            elif not events:
                events = fetch_events(cfg, now)
            ev_version = feed.version if feed else 0
            if lay.get("status_bar", True) and monitor is None:
                monitor = StatusMonitor()
            elif not lay.get("status_bar", True) and monitor is not None:
                monitor.stop()
                monitor = None
            if pcfg["mode"] != "off" and time.monotonic() - pstatus_at >= 2:       # re-read status.json every 2 s
                pstatus, pstatus_at = load_status(pcfg["file"]), time.monotonic()
            view = ("calendar", None)
            if pcfg["mode"] == "rotate":
                view = rotation.pick(time.monotonic(), pstatus)
            lights.update(events, now)                  # smart lights follow the agenda (webhook, background thread)
            hit = pick_alert(events, now, alerts, alert_state)
            wait = None
            if hit:
                flip ^= 1                         # toggle on every frame (sending takes ~2 s over the serial link)
                img = render_alert(hit[0], now, orientation, flip, locale, lay.get("appearance", "dark"))
                t_send = time.monotonic()
                disp.show(img)
                alert_on, last_key, last_sig, last_clock = True, None, None, None
                wait = max(0.0, alerts["blink_interval"] - (time.monotonic() - t_send))   # minimum time per frame
            elif view[0] == "page":                  # status page: replaces the calendar for a few seconds
                flip = 0
                keys = page_keys(pstatus)
                img = render_page(view[1], pstatus, orientation, locale, lay.get("appearance", "dark"),
                                  keys.index(view[1]) if view[1] in keys else 0, len(keys))
                key = ("page", img.tobytes())
                if key != last_key:
                    disp.show(img)
                    last_key, last_sig, last_clock, alert_on = key, None, None, False
            else:
                flip = 0
                if alert_on:                      # the alert is over: redraw the normal screen
                    alert_on, last_key, last_sig, last_clock = False, None, None, None
                status = monitor.get() if monitor else None
                # re-render only when something that can change the picture changed (minute, calendars, config, status)
                strip = pcfg["mode"] == "strip"
                sig = (now.replace(second=0, microsecond=0), ev_version, cfg_version, status,
                       strip and json.dumps(pstatus, sort_keys=True))
                if sig != last_sig:
                    last_sig = sig
                    img = render(events, now.replace(second=0, microsecond=0), orientation, ws,
                                 lay.get("agenda_first", True), lay.get("event_background", False), locale,
                                 lay.get("theme", "default"), lay.get("show_calendar", True),
                                 lay.get("calendar_view", "month"), lay.get("appearance", "dark"),
                                 bool(lay.get("status_bar", True)), status, with_clock=False,
                                 strip=strip, panel_status=pstatus)
                    key = img.tobytes()           # only resend the full frame when the picture really changed
                    if key != last_key:
                        disp.show(img)            # ~2 s over the serial link
                        last_key, last_clock = key, None
                # the clock (with seconds) is a tiny region: updated every second, even though a full frame takes ~2 s
                if last_clock != now.replace(microsecond=0):
                    last_clock = now.replace(microsecond=0)
                    c_img, (cx, cy) = render_clock(now, orientation, lay.get("agenda_first", True),
                                                   lay.get("show_calendar", True), lay.get("calendar_view", "month"),
                                                   lay.get("appearance", "dark"), bool(lay.get("status_bar", True)))
                    disp.show_region(c_img, cx, cy)
            if a.once:
                break
            if wait is None:                      # next tick just after the next whole second of the wall clock
                wait = 1.0 - (now.microsecond / 1e6) + 0.02
                wait = max(0.05, min(wait, 1.0))
            end = time.monotonic() + wait
            while not stop and time.monotonic() < end:   # short steps so SIGTERM is handled promptly
                time.sleep(0.05)
    finally:
        if feed:
            feed.stop()
        if monitor:
            monitor.stop()
        disp.close()


if __name__ == "__main__":
    main()
