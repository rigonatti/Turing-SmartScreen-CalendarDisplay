# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Flashing alert before each event."""
from __future__ import annotations

import time
from datetime import datetime, timedelta

from .render import Event


SECOND_FLASH_SECONDS = 3     # the "second flash" at event time always lasts 3 s


def alert_settings(cfg: dict) -> dict:
    a = dict(cfg.get("alerts") or {})
    mins = a.get("minutes_before", 5)
    mins = {int(m) for m in (mins if isinstance(mins, list) else [mins])}
    # "second flash" = an extra alert at event time. If the first flash is already "at event time" (0),
    # that one takes precedence and the second flash is disabled (and vice versa in the settings page).
    a["second_flash"] = bool(a.get("second_flash", False)) and 0 not in mins
    if a["second_flash"]:
        mins.add(0)
    a["minutes_before"] = sorted(mins, reverse=True)
    a.setdefault("enabled", True)
    a.setdefault("flash_seconds", 3)
    a.setdefault("blink_interval", 1.0)
    a.setdefault("only_calendars", [])
    return a


def pick_alert(events: list[Event], now: datetime, settings: dict,
               state: dict | None = None, clock=time.monotonic) -> tuple[Event, int] | None:
    """Return (event, minutes_before) for the alert that is active right now, or None.

    An alert starts once (start - N min) has passed and lasts exactly flash_seconds (3 s for the second flash at
    event time), counted from the first
    frame shown (`state` remembers when each alert began, so the duration doesn't depend on the slow serial link).
    Without `state`, a fixed window from the trigger time is used (handy in tests)."""
    if not settings["enabled"]:
        return None
    only = settings["only_calendars"]
    for e in events:                                     # already sorted by start time
        if e.all_day or (only and e.calendar not in only):
            continue
        for m in sorted(settings["minutes_before"]):     # the most recent trigger already reached
            trigger = e.start - timedelta(minutes=m)
            if trigger > now:
                continue
            flash = SECOND_FLASH_SECONDS if (m == 0 and settings["second_flash"]) else settings["flash_seconds"]
            # the "at event time" alert (m=0) tolerates a few seconds of loop delay
            if now >= e.start + (timedelta(seconds=10) if m == 0 else timedelta(0)):
                break
            if state is None:
                if now < trigger + timedelta(seconds=flash):
                    return e, m
            else:
                key = (e.title, e.start, e.calendar, m)
                started = state.setdefault(key, clock())
                if clock() - started < flash:
                    return e, m
            break
    return None
