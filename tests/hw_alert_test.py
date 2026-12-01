# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Hardware test (run on the Pi with the monitor stopped): sends 8 alert frames and times each one.
python tests/hw_alert_test.py [config.yaml]"""
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gcal.display import RealDisplay
from gcal.render import Event, render_alert
from gcal.sources import load_config

cfg = load_config(sys.argv[1] if len(sys.argv) > 1 else "config.yaml")
d = dict(cfg["display"])
o = d.pop("orientation")
disp = RealDisplay(o, **d)
now = datetime.now()
ev = Event("Alert test - team sync", now + timedelta(minutes=5),
           now + timedelta(minutes=35), "#0F9D58", False, "Work")
for i in range(8):
    t = time.monotonic()
    disp.show(render_alert(ev, now, o, i % 2))
    print("frame", i, round(time.monotonic() - t, 2), "s", flush=True)
disp.close()
