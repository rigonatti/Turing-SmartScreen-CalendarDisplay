# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Preview with real data: python -m gcal --config config.yaml [--orientation landscape] [--out out/live.png]"""
import argparse
import logging
from datetime import datetime

from .render import render
from .sources import fetch_events, load_config
from .system import collect

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="config.yaml")
ap.add_argument("--orientation")
ap.add_argument("--out", default="out/live.png")
a = ap.parse_args()
logging.basicConfig(level=logging.INFO)
cfg = load_config(a.config)
now = datetime.now()
events = fetch_events(cfg, now)
ori = a.orientation or cfg["display"].get("orientation", "portrait")
ws = 0 if cfg["week_start"] == "monday" else 6
lay = cfg.get("layout", {})
status_bar = bool(lay.get("status_bar", True))
render(events, now, ori, ws, lay.get("agenda_first", True), lay.get("event_background", False), cfg.get("locale", "en"),
       lay.get("theme", "default"), lay.get("show_calendar", True), lay.get("calendar_view", "month"),
       lay.get("appearance", "dark"), status_bar, collect() if status_bar else None).save(a.out)
print(f"{len(events)} events -> {a.out}")
