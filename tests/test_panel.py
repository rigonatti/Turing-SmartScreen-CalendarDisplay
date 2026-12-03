# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
import json, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gcal.panel import (DEFAULTS, STALE_S, Rotation, level_of, load_status, overall, page_keys, page_rows, panel_config,
                        render_page, STRINGS)
from gcal.render import render

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def status(**over):
    d = {"updated_at": NOW.isoformat(), "overall": "ok",
         "pi": {"temp_c": 50, "cpu_pct": 5, "ram_pct": 30, "disk_pct": 60, "files_pct": 40, "level": "ok"},
         "vps": {"up": True, "latency_ms": 38, "level": "ok"}, "ci": None,
         "backup": {"status": "ok", "last_ok_at": None, "age_h": 12, "level": "ok", "down": []},
         "services": {"total": 18, "down": [], "level": "ok"}}
    d.update(over)
    return d


# config: invalid mode falls back to off; defaults filled
assert panel_config({})["mode"] == "off" and panel_config({"status_panel": {"mode": "x"}})["mode"] == "off"
assert panel_config({"status_panel": {"mode": "rotate"}})["page_seconds"] == DEFAULTS["page_seconds"]

# stale / missing / broken status.json = None ("no data")
tmp = Path(tempfile.mkdtemp())
f = tmp / "status.json"
assert load_status(str(f), NOW) is None                                          # missing
f.write_text("{not json")
assert load_status(str(f), NOW) is None                                          # corrupt
f.write_text(json.dumps(status()))
assert load_status(str(f), NOW + timedelta(seconds=STALE_S - 1)) is not None
assert load_status(str(f), NOW + timedelta(seconds=STALE_S + 1)) is None         # collector stopped: "no data" in 3 min

# pages
assert page_keys(None) == ["no_data"]
assert page_keys(status()) == ["pi", "vps", "backup", "services"]
assert page_keys(status(ci={"repo": "x", "last_run": "success"}))[-1] == "ci"
ci = {"level": "bad", "runs": [{"repo": "A", "result": "success"}, {"repo": "B", "result": "failure"},
                               {"repo": "C", "result": "running"}]}
rows, lv = page_rows("ci", status(ci=ci), STRINGS["pt-BR"])
assert lv == "bad" and [r[0] for r in rows] == ["A", "B", "C"] and rows[1][1:] == ("Falhou", "bad"), rows
assert rows[2][1:] == ("Rodando", "ok") and level_of(status(ci=ci), "ci") == "bad"
render_page("ci", status(ci=ci), "landscape", "pt-BR")
assert level_of(None, "pi") == "bad" and level_of(status(), "ci") == "none" and overall(None) == "bad"

# rotation, normal mode: calendar first, then each page in turn, then the cycle repeats
rot = Rotation({"calendar_seconds": 40, "page_seconds": 10, "pin_on_problem": True})
ok = status()
assert rot.pick(0, ok) == ("calendar", None) and rot.pick(39, ok) == ("calendar", None)
assert [rot.pick(40 + 10 * i, ok) for i in range(4)] == [("page", k) for k in ("pi", "vps", "backup", "services")]
assert rot.pick(80, ok) == ("calendar", None)                                    # cycle = 40 + 4 * 10 = 80
# a warning does not pin; a problem (bad) pins only the failing page
warn = status(overall="warn", backup={**ok["backup"], "level": "warn"})
assert rot.pick(0, warn) == ("calendar", None)
bad = status(overall="bad", services={"total": 18, "down": ["Komga"], "level": "bad"})
assert all(rot.pick(t, bad) == ("page", "services") for t in (0, 5, 39, 40, 123))
two = status(overall="bad", vps={"up": False, "latency_ms": None, "level": "bad"},
             services={"total": 18, "down": ["Komga"], "level": "bad"})
assert {rot.pick(t, two) for t in range(0, 40)} == {("page", "vps"), ("page", "services")}
# no data pins "no data"
assert rot.pick(7, None) == ("page", "no_data")
# without pin_on_problem the cycle goes on even when bad
free = Rotation({"calendar_seconds": 40, "page_seconds": 10, "pin_on_problem": False})
assert free.pick(0, bad) == ("calendar", None)

# rows (texts, levels) in both languages
for loc in STRINGS:
    S = STRINGS[loc]
    rows, lv = page_rows("pi", status(), S)
    assert [r[2] for r in rows] == ["ok"] * 5 and lv == "ok"
    rows, lv = page_rows("services", bad, S)
    assert rows == [(S["down"], "Komga", "bad")] and lv == "bad"
    rows, lv = page_rows("backup", status(backup={"status": "down", "age_h": 50, "level": "bad", "down": ["Espelho Git"]}), S)
    assert lv == "bad" and rows[-1] == (S["failing"], "Espelho Git", "bad")
    rows, lv = page_rows("vps", status(vps=None), S)
    assert lv == "none"
assert page_rows("pi", status(pi={**ok["pi"], "temp_c": 76, "level": "bad"}), STRINGS["en"])[0][0][2] == "bad"

# APIs grid page: only appears when the collector reports keys; renders in every orientation; red on a down key
K = {"level": "bad", "items": [{"name": "Agente", "up": True}, {"name": "Dike", "up": False}, {"name": "Compras", "up": True},
                               {"name": "Esteira", "up": True}, {"name": "Clarus", "up": True}]}
assert "keys" not in page_keys(ok) and page_keys(status(keys=K))[-1] == "keys"
assert "keys" not in page_keys(status(keys={"level": "ok", "items": []}))
assert level_of(status(keys=K), "keys") == "bad"
for o, size in (("landscape", (480, 320)), ("portrait", (320, 480))):
    assert render_page("keys", status(keys=K), o, "pt-BR", "dark", 4, 6).size == size
    assert render_page("keys", status(keys={"level": "ok", "items": []}), o).size == size

# rendering: sizes for every orientation, pages and strip
for o, size in (("landscape", (480, 320)), ("reverse_landscape", (480, 320)), ("portrait", (320, 480)), ("reverse_portrait", (320, 480))):
    for k in page_keys(ok) + ["no_data"]:
        assert render_page(k, ok if k != "no_data" else None, o, "pt-BR", "light", 0, 4).size == size
    img = render([], datetime(2026, 12, 3, 12, 0), o, 0, True, False, "en", "default", True, "month", "dark", True, None,
                 strip=True, panel_status=bad)
    assert img.size == size
    assert render([], datetime(2026, 12, 3, 12, 0), o, strip=True, panel_status=None).size == size   # strip with no data
# without strip nothing changes: same size, no extra bar
assert render([], datetime(2026, 12, 3, 12, 0), "landscape").size == (480, 320 - 0)
print("ok")
