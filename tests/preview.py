# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Generates preview PNGs with fake events: python3 tests/preview.py"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gcal.render import APPEARANCES, Event, render
from gcal.system import NetStatus

now = datetime(2026, 12, 1, 14, 20, 37)
def at(days, h, m=0, dur=60): 
    s = (now + timedelta(days=days)).replace(hour=h, minute=m, second=0)
    return s, s + timedelta(minutes=dur)

P, T, I = "#4285F4", "#0F9D58", "#FF9500"
NAMES = {P: "Personal", T: "Work", I: "Home"}
events = []
for days, h, m, dur, title, col in [
    (0, 14, 0, 60, "Team sync", T), (0, 17, 30, 45, "Dentist", I),
    (1, 9, 0, 30, "Daily stand-up", T), (1, 19, 0, 120, "Family dinner", P),
    (3, 10, 0, 90, "Proposal review", T), (6, 8, 0, 60, "Gym", P),
    (9, 15, 0, 60, "Doctor appointment", I), (14, 20, 0, 180, "Secret Santa", P),
    (-3, 11, 0, 60, "Past event", P), (-1, 16, 0, 60, "Yesterday", T), (19, 9, 0, 60, "Flight", I),
]:
    s, e = at(days, h, m, dur); events.append(Event(title, s, e, col, False, NAMES[col]))
events.append(Event("Holiday", now.replace(hour=0, minute=0) + timedelta(days=24),
                    now.replace(hour=0, minute=0) + timedelta(days=25), I, all_day=True, calendar="Home"))

out = Path(__file__).resolve().parent.parent / "out"; out.mkdir(exist_ok=True)
for o in ("portrait", "landscape"):
    for first in (True, False):
        for bg in (False, True):
            name = f"preview_{o}_{'agenda' if first else 'mes'}_{'bg' if bg else 'barra'}.png"
            render(events, now, o, 0, first, bg, "en").save(out / name)
            print(out / name)
render(events, now, "landscape", 0, True, True, "pt-BR").save(out / "preview_landscape_pt-BR.png")
for o in ("portrait", "landscape"):
    for th in ("default", "rigonatti"):
        for bg in (False, True):
            render(events, now, o, 0, True, bg, "en", th, calendar_view="week").save(out / f"preview_week_{th}_{o}_{'bg' if bg else 'barra'}.png")
for o in ("portrait", "landscape"):
    for th in ("default", "rigonatti"):
        render(events, now, o, 0, True, True, "en", th, show_calendar=False).save(out / f"preview_agenda_only_{th}_{o}.png")
for o in ("portrait", "landscape"):
    for bg in (False, True):
        render(events, now, o, 0, True, bg, "en", "rigonatti").save(out / f"preview_rigonatti_{o}_{'bg' if bg else 'barra'}.png")

# light/dark and the status bar
ST = NetStatus("192.168.68.20", "wifi", "wlan0", True, True, "Home-5G", 3, 112, 238, 47)
ST_ETH = NetStatus("10.0.0.5", "ethernet", "eth0", True, True, None, None, 112, 238, 47)
for ap in APPEARANCES:
    for o in ("portrait", "landscape"):
        render(events, now, o, 0, True, True, "en", "rigonatti", appearance=ap).save(out / f"preview_appearance_{ap}_{o}.png")
        render(events, now, o, 0, True, True, "en", "rigonatti", appearance=ap, status_bar=True,
               status=ST if o == "landscape" else ST_ETH).save(out / f"preview_statusbar_{ap}_{o}.png")
