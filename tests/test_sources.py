# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
import sys, tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gcal.sources import fetch_events

cfg = {"timezone": "America/Sao_Paulo", "ignore": {"description_contains": ["Bloquear Horário"], "title_equals": ["busy"]}, "calendars": [
    {"name": "A", "type": "ics", "url": str(ROOT / "tests/sample_a.ics"), "color": "#4285F4"},
    {"name": "B", "type": "ics", "url": str(ROOT / "tests/sample_b.ics"), "color": "#0F9D58"},
    {"name": "Quebrado", "type": "ics", "url": "/nao/existe.ics", "color": "#FF9500"}]}
now = datetime(2026, 12, 1, 14, 20)
with tempfile.TemporaryDirectory() as d:
    evs = fetch_events(cfg, now, d)
    got = [(e.title, e.start.strftime("%d %H:%M"), e.all_day) for e in evs]
    for g in got: print(g)
    assert ("Dentista", "01 17:00", False) in got
    assert ("Call EUA", "01 17:00", False) in got            # 15:00 NY = 17:00 SP (no daylight saving in effect)
    assert [g for g in got if g[0].startswith("Daily")] and len([g for g in got if g[0].startswith("Daily")]) == 3
    assert ("Daily (UTC)", "02 09:00", False) in got          # 12Z -> 09h SP
    assert ("Natal", "25 00:00", True) in got
    assert not any(g[0] == "Cancelado" for g in got)
    assert not any(g[0] == "Busy" for g in got)
    assert any(g[0] == "Busy week planning" for g in got)   # only the exact title is ignored
    assert not any(g[0] == "Ocupado" for g in got)             # description "Bloquear Horário" is ignored
    assert sum(g[0].lower() == "dentista" for g in got) == 1    # duplicata entre contas removida
    # cache: a second fetch with source A removed uses the cache
    cfg["calendars"][0]["url"] = "/nao/existe.ics"
    assert any(e.title == "Dentista" for e in fetch_events(cfg, now, d))
print("ok")
