# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gcal.alerts import alert_settings, pick_alert
from gcal.render import Event, render_alert

t = datetime(2026, 12, 1, 15, 0)
ev = [Event("A", t, t + timedelta(hours=1), "#4285F4", False, "Work"),
      Event("Dia", t.replace(hour=0), t.replace(hour=0) + timedelta(days=1), "#FF9500", True, "Home")]
S = alert_settings({})
assert S["minutes_before"] == [5] and S["flash_seconds"] == 3
at = lambda **k: pick_alert(ev, t - timedelta(**k), S)
assert at(minutes=6) is None                       # cedo demais
assert at(minutes=5)[0].title == "A"               # starts exactly 5 min before
assert at(minutes=4, seconds=58)[0].title == "A"
assert at(minutes=4, seconds=50) is None           # after flash_seconds (3 s)
assert pick_alert(ev, t, S) is None                # already started
S2 = alert_settings({"alerts": {"minutes_before": [10, 5], "flash_seconds": 60}})
assert pick_alert(ev, t - timedelta(minutes=10), S2)[1] == 10
assert pick_alert(ev, t - timedelta(minutes=5), S2)[1] == 5
assert pick_alert(ev, t - timedelta(minutes=7), S2) is None
assert pick_alert(ev, t - timedelta(minutes=5), alert_settings({"alerts": {"enabled": False}})) is None
assert pick_alert(ev, t - timedelta(minutes=5), alert_settings({"alerts": {"only_calendars": ["Home"]}})) is None
# with state: exact duration from the 1st frame, even with a slow loop
clk = [100.0]
st: dict = {}
S3 = alert_settings({"alerts": {"flash_seconds": 3}})
p = lambda mins: pick_alert(ev, t - timedelta(minutes=mins), S3, st, lambda: clk[0])
assert p(5.0) is not None                 # flash starts at clk=100
clk[0] = 102.9
assert p(4.9) is not None                 # still within the 3 s
clk[0] = 103.1
assert p(4.8) is None                     # over; does not repeat
clk[0] = 200
assert p(4.0) is None
# started late (service restarted 2 min before the event): still alerts once
st2: dict = {}
assert pick_alert(ev, t - timedelta(minutes=2), S3, st2, lambda: 0.0) is not None
# "at event time" (0 min)
S0 = alert_settings({"alerts": {"minutes_before": 0, "flash_seconds": 3}})
assert pick_alert(ev, t - timedelta(seconds=1), S0) is None
assert pick_alert(ev, t, S0)[1] == 0
assert pick_alert(ev, t + timedelta(seconds=2), S0)[1] == 0
assert pick_alert(ev, t + timedelta(seconds=4), S0) is None
st0: dict = {}
assert pick_alert(ev, t + timedelta(seconds=6), S0, st0, lambda: 0.0) is not None   # loop was 6 s late
assert pick_alert(ev, t + timedelta(minutes=30), S0, st0, lambda: 0.0) is None     # event in progress: no alert
(Path(__file__).resolve().parent.parent / "out").mkdir(exist_ok=True)
# second flash: extra 3 s flash at event time, on top of the first flash
SF = alert_settings({"alerts": {"minutes_before": 5, "flash_seconds": 10, "second_flash": True}})
assert SF["second_flash"] and SF["minutes_before"] == [5, 0]
assert pick_alert(ev, t - timedelta(minutes=5), SF)[1] == 5                       # first flash still works
assert pick_alert(ev, t - timedelta(minutes=2), SF) is None
stf: dict = {}
clk2 = [50.0]
q = lambda dt: pick_alert(ev, t + timedelta(seconds=dt), SF, stf, lambda: clk2[0])
assert q(0)[1] == 0                                                              # at event time
clk2[0] = 52.9
assert q(2.9) is not None                                                        # 3 s, not the first flash's 10 s
clk2[0] = 53.1
assert q(3.1) is None
assert pick_alert(ev, t + timedelta(seconds=11), SF) is None                      # nothing once the event is under way
# mutual exclusion: first flash "at event time" disables the second flash
SX = alert_settings({"alerts": {"minutes_before": 0, "second_flash": True, "flash_seconds": 7}})
assert SX["second_flash"] is False and SX["minutes_before"] == [0]
SL = alert_settings({"alerts": {"minutes_before": [10, 0], "second_flash": True}})
assert SL["second_flash"] is False
assert alert_settings({})["second_flash"] is False
# "starting now" text on the alert screen at event time
assert render_alert(ev[0], t, "portrait", 0).tobytes() != render_alert(ev[0], t - timedelta(minutes=5), "portrait", 0).tobytes()
for o in ("portrait", "landscape"):
    for ph in (0, 1):
        im = render_alert(Event("Very long meeting title about the quarterly strategy review with the board and customers", t, t, "#FF9500", False, "Work"), t - timedelta(minutes=5), o, ph)
        im.save(Path(__file__).resolve().parent.parent / "out" / f"alert_{o}_{ph}.png")
from gcal.render import render
im_en = render([ev[0]], t - timedelta(minutes=2), "portrait", 0, True, False, "en")
im_pt = render([ev[0]], t - timedelta(minutes=2), "portrait", 0, True, False, "pt-BR")
assert im_en.tobytes() != im_pt.tobytes()                      # idioma muda o desenho
assert render_alert(ev[0], t - timedelta(minutes=5), "portrait", 0, "xx").tobytes() == render_alert(ev[0], t - timedelta(minutes=5), "portrait", 0, "en").tobytes()  # unknown language -> English
# every theme x orientation x locale x background renders, with 0, 1 and many events
many = [Event(f"Event {i} with a fairly long title to force wrapping", t + timedelta(hours=i, days=i // 3), t + timedelta(hours=i + 1, days=i // 3), "#4285F4", i % 4 == 0, "Work") for i in range(12)]
for theme in ("default", "rigonatti"):
    for o in ("portrait", "landscape", "reverse_landscape"):
        for loc in ("en", "pt-BR"):
            for bg in (False, True):
                for evs in ([], many[:1], many):
                    render(evs, t - timedelta(minutes=30), o, 0, True, bg, loc, theme)
                    render(evs, t - timedelta(minutes=30), o, 0, True, bg, loc, theme, show_calendar=False)
                    for ws in (0, 6):
                        render(evs, t - timedelta(minutes=30), o, ws, True, bg, loc, theme, calendar_view="week")
                    render(evs, t - timedelta(minutes=30), o, 0, False, bg, loc, theme)
assert render(many, t, "landscape", 0, True, False, "en", "rigonatti").tobytes() != render(many, t, "landscape", 0, True, False, "en", "default").tobytes()
assert render(many, t, "landscape", 0, True, False, "en", "default", show_calendar=False).tobytes() != render(many, t, "landscape", 0, True, False, "en", "default").tobytes()
assert render(many, t, "portrait", 0, True, False, "en", "default", calendar_view="week").tobytes() != render(many, t, "portrait", 0, True, False, "en", "default").tobytes()
# the weekly strip wins over show_calendar (the settings page keeps "show monthly calendar" off for it)
wk_on = render(many, t, "portrait", 0, True, False, "en", "default", show_calendar=True, calendar_view="week")
wk_off = render(many, t, "portrait", 0, True, False, "en", "default", show_calendar=False, calendar_view="week")
assert wk_on.tobytes() == wk_off.tobytes()
assert wk_off.tobytes() != render(many, t, "portrait", 0, True, False, "en", "default", show_calendar=False).tobytes()   # != agenda-only
print("ok")
