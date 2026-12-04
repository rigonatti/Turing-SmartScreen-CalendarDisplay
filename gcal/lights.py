# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Smart lights follow the agenda: tells a webhook (e.g. Home Assistant) what the lights should do.

Three modes, computed from the same (already filtered) events the screen shows:
  pre      an event starts within `minutes_before` minutes
  ativo    an event is happening now
  apagado  nothing happening
Each message is JSON: {"modo": "pre"|"ativo"|"apagado", "cor": "#RRGGBB", "titulo": "...", "calendario": "..."}.
Messages are sent from a background thread (a slow webhook never stalls the clock) only when the state changes;
"ativo" is repeated every `repeat_seconds` to correct a missed message, "pre" and "apagado" are not repeated
("pre" would restart the pulse; "apagado" would switch off lights used for something else)."""
from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from .render import Event

log = logging.getLogger("gcal")
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def lights_settings(cfg: dict) -> dict:
    """Normalised `lights:` section. Off unless `enabled: true` and a `webhook_url` are present."""
    c = dict(cfg.get("lights") or {})
    c["enabled"] = bool(c.get("enabled", False)) and bool(c.get("webhook_url"))
    c["minutes_before"] = max(0, float(c.get("minutes_before", 5)))
    c["repeat_seconds"] = max(0, float(c.get("repeat_seconds", 300)))
    c["only_calendars"] = list(c.get("only_calendars") or [])
    return c


def _color(e: Event) -> str:
    return e.color if _HEX.match(e.color or "") else "#FFFFFF"


def desired_state(events: list[Event], now: datetime, settings: dict) -> dict:
    """What the lights should do right now. "pre" wins over "ativo" (the next event is announced even while one runs);
    among several running events the one that started last wins; all-day events never light anything."""
    only = settings["only_calendars"]
    pre_window = timedelta(minutes=settings["minutes_before"])
    pre, active = [], []
    for e in events:
        if e.all_day or (only and e.calendar not in only) or e.end <= e.start:
            continue
        if e.start - pre_window <= now < e.start:
            pre.append(e)
        elif e.start <= now < e.end:
            active.append(e)
    if pre:
        e = min(pre, key=lambda x: x.start)
        return {"modo": "pre", "cor": _color(e), "titulo": e.title, "calendario": e.calendar}
    if active:
        e = max(active, key=lambda x: x.start)
        return {"modo": "ativo", "cor": _color(e), "titulo": e.title, "calendario": e.calendar}
    return {"modo": "apagado"}


def post_json(url: str, payload: dict, timeout: float = 5.0) -> None:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read()


class Lights:
    """Decides when to send and sends in a background thread. `post` and `clock` are injectable for tests."""

    RETRY_SECONDS = 15                          # wait after a failed delivery before trying again

    def __init__(self, cfg: dict, post=post_json, clock=time.monotonic, threaded: bool = True):
        self.settings = lights_settings(cfg)
        self._post, self._clock = post, clock
        self.last: dict | None = None           # last state delivered (None before the first delivery)
        self.last_at = -1e9
        self._inflight: dict | None = None      # handed to the worker, not delivered yet
        self._next_try = -1e9
        self._q: queue.Queue = queue.Queue(maxsize=1)
        self._threaded = threaded
        if threaded:
            threading.Thread(target=self._worker, name="gcal-lights", daemon=True).start()

    def configure(self, cfg: dict) -> None:
        old = self.settings
        self.settings = lights_settings(cfg)
        if self.settings.get("webhook_url") != old.get("webhook_url"):
            self.last = None                    # new destination: send the current state again

    def update(self, events: list[Event], now: datetime) -> bool:
        """Call every loop. Returns True when a message was handed over for delivery."""
        if not self.settings["enabled"]:
            return False
        state = desired_state(events, now, self.settings)
        t = self._clock()
        if state == self.last:                  # delivered: only "ativo" is repeated, to correct a missed message
            due = (state["modo"] == "ativo" and self.settings["repeat_seconds"] > 0
                   and t - self.last_at >= self.settings["repeat_seconds"])
            if not due or self._inflight == state or t < self._next_try:
                return False
            return self._send(state, t)
        if state == self._inflight or t < self._next_try:
            return False
        if state["modo"] == "apagado" and self.last is None:
            self.last = state                   # at start-up don't switch off lights something else may be using
            return False
        return self._send(state, t)

    def _send(self, state: dict, t: float) -> bool:
        if self._threaded:
            try:
                self._q.get_nowait()            # keep only the newest message
            except queue.Empty:
                pass
            self._inflight = state
            self._q.put((state, t))
            return True
        return self._deliver(state, t)

    def _deliver(self, state: dict, t: float) -> bool:
        try:
            self._post(self.settings["webhook_url"], state)
        except Exception as exc:                # failed: try again after RETRY_SECONDS
            log.error("lights webhook failed (%s); retrying in %ds", exc, self.RETRY_SECONDS)
            self._inflight = None
            self._next_try = t + self.RETRY_SECONDS
            return False
        self._inflight = None
        self.last, self.last_at = state, t
        log.info("lights: %s %s", state["modo"], state.get("titulo", ""))
        return True

    def _worker(self) -> None:
        while True:
            state, t = self._q.get()
            self._deliver(state, t)
