# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Seconds clock (partial updates), status bar, system status parsers and light/dark appearance."""
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gcal.render import (APPEARANCES, BAR_FONT, BAR_H, LOCALES, SIZES, STRINGS, Event, _clock_geom, _font, _header_geometry,
                         render, render_alert, render_clock)
from gcal.system import NetStatus, iface_kind, parse_default_iface, parse_wireless_bars

t = datetime(2026, 12, 2, 14, 20, 37)
ev = [Event("Team sync", t.replace(minute=0), t.replace(hour=15), "#0F9D58", False, "Work"),
      Event("Dentist", t.replace(hour=17, minute=30), t.replace(hour=18), "#FF9500", False, "Home")]
ORIS = ("portrait", "landscape", "reverse_portrait", "reverse_landscape")
VIEWS = [(True, "month", True), (False, "month", True), (True, "month", False), (True, "week", True)]   # agenda_first, view, show_calendar

# 1) partial clock update == full frame: base frame + clock region pasted at its position is pixel-identical
for o in ORIS:
    for agenda_first, view, show in VIEWS:
        for sb in (False, True):
            for ap in APPEARANCES:
                for loc in LOCALES:
                    kw = dict(agenda_first=agenda_first, show_calendar=show, calendar_view=view, appearance=ap, locale=loc)
                    st = NetStatus("192.168.68.20", "wifi", "wlan0", True, True, "Home", 3, 112, 238, 47)
                    full = render(ev, t, o, 0, event_background=False, theme="rigonatti", status_bar=sb,
                                  status=st if sb else None, with_clock=True, **kw)
                    base = render(ev, t, o, 0, event_background=False, theme="rigonatti", status_bar=sb,
                                  status=st if sb else None, with_clock=False, **kw)
                    c_img, (cx, cy) = render_clock(t, o, agenda_first, show, view, ap, sb)
                    assert 0 <= cx and 0 <= cy and cx + c_img.width <= base.width and cy + c_img.height <= base.height
                    base.paste(c_img, (cx, cy))
                    assert ImageChops.difference(full, base).getbbox() is None, (o, agenda_first, view, show, sb, ap, loc)

# 2) the seconds only change the clock region: two times with different seconds give the same base frame
b1 = render(ev, t, "landscape", with_clock=False)
b2 = render(ev, t + timedelta(seconds=5), "landscape", with_clock=False)
assert ImageChops.difference(b1, b2).getbbox() is None
c1, _ = render_clock(t, "landscape")
c2, _ = render_clock(t + timedelta(seconds=5), "landscape")
assert ImageChops.difference(c1, c2).getbbox() is not None
# the clock region is small (that's what makes a 1 Hz update possible: ~300 KB per full frame vs a few KB here)
assert all(render_clock(t, o)[0].width * render_clock(t, o)[0].height * 2 < 16_000 for o in ORIS)      # RGB565: 2 bytes/pixel, <= ~16 KB (a full frame is ~300 KB)

# 3) the clock never overlaps the date text of the header, in any layout or language
scratch = ImageDraw.Draw(Image.new("RGB", (10, 10)))
for o in ("portrait", "landscape"):
    for agenda_first, view, show in VIEWS:
        box, big = _header_geometry(o, agenda_first, show, view)
        rx, ry, rw, rh = _clock_geom(box, big)["region"]
        for loc in LOCALES:
            S = STRINGS[loc]
            widest = max([scratch.textlength(d.capitalize(), font=_font(True, 17)) for d in S["days"]] +
                         [scratch.textlength(S["date"].format(day=dd, month=m), font=_font(False, 14))
                          for m in S["months"] for dd in (28, 30, 31)])
            assert rx + rw <= box[2] - 12 - widest, (o, view, loc, rx + rw, box[2] - 12 - widest)
        assert ry + rh <= box[3] + 4                                           # stays inside the header

# 4) status bar: every state renders, both locales/orientations/appearances; it changes the picture; content shrinks
states = {
    "wifi": NetStatus("192.168.68.20", "wifi", "wlan0", True, True, "A-very-long-wifi-network-name-5G", 4, 112, 238, 47),
    "eth": NetStatus("10.0.0.5", "ethernet", "eth0", True, True, None, None, 9, 58, 16),
    "no_internet": NetStatus("192.168.1.9", "wifi", "wlan0", True, False, "Home", 1, 30, 58, 52),
    "down": NetStatus(None, "ethernet", "eth0", False, False, None, None, 30, 58, 52),
    "unknown": NetStatus("172.16.0.2", None, None, True, None, None, None, 1000, 2000, 50),
}
seen = set()
for name, st in states.items():
    for o in ORIS:
        for ap in APPEARANCES:
            for loc in LOCALES:
                im = render(ev, t, o, status_bar=True, status=st, appearance=ap, locale=loc)
                assert im.size == SIZES["portrait" if "portrait" in o else "landscape"]
    seen.add(render(ev, t, "portrait", status_bar=True, status=st).crop((0, 0, 320, BAR_H)).tobytes())
assert len(seen) == len(states)                                                # each state looks different
assert render(ev, t, "portrait", status_bar=True, status=None).size == (320, 480)
plain = render(ev, t, "portrait")
withbar = render(ev, t, "portrait", status_bar=True, status=states["eth"])
assert plain.tobytes() != withbar.tobytes()
assert hash(states["wifi"]) != hash(states["eth"])                              # frozen -> usable as a change signature

# the bar is tall enough for its text, and the toggle still reserves exactly BAR_H pixels of height
asc, desc = _font(False, BAR_FONT).getmetrics()
assert BAR_H >= 20 and BAR_FONT >= 11 and asc + desc <= BAR_H - 4, (BAR_H, BAR_FONT, asc + desc)
assert render(ev, t, "landscape", status_bar=True, status=states["eth"]).size == render(ev, t, "landscape").size
assert ImageChops.difference(render(ev, t, "landscape", status_bar=True, status=states["eth"]).crop((0, BAR_H, 480, 320)),
                             Image.new("RGB", (480, 320 - BAR_H))).getbbox() is not None                       # content below the bar

# 5) light / dark appearance
dark, light = render(ev, t, "landscape", appearance="dark"), render(ev, t, "landscape", appearance="light")
assert dark.getpixel((2, 2)) != light.getpixel((2, 2)) and sum(light.getpixel((2, 2))) > sum(dark.getpixel((2, 2)))
assert render(ev, t, "landscape", appearance="nope").tobytes() == dark.tobytes()                  # unknown -> dark
assert render_alert(ev[0], t, "landscape", 1, "en", "light").tobytes() != render_alert(ev[0], t, "landscape", 1, "en", "dark").tobytes()
for ap in APPEARANCES:                                                                             # every combination renders
    for theme in ("default", "rigonatti"):
        for bg in (False, True):
            for sb in (False, True):
                render(ev, t, "portrait", 0, True, bg, "en", theme, True, "month", ap, sb, states["wifi"] if sb else None)
                render(ev, t, "landscape", 0, False, bg, "pt-BR", theme, False, "month", ap, sb, states["down"] if sb else None)

# 6) system status parsers
ROUTE = ("Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT\n"
         "wlan0\t00000000\t0144A8C0\t0003\t0\t0\t600\t00000000\t0\t0\t0\n"
         "eth0\t00000000\t0144A8C0\t0003\t0\t0\t100\t00000000\t0\t0\t0\n"
         "eth0\t0044A8C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\t0\t0\t0\n")
assert parse_default_iface(ROUTE) == "eth0"                                     # lowest metric wins
assert parse_default_iface("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n") is None
WIRELESS = ("Inter-| sta-|   Quality        |   Discarded packets               | Missed | WE\n"
            " face | tus | link level noise |  nwid  crypt   frag  retry   misc | beacon | 22\n"
            "wlan0: 0000   70.  -40.  -256        0      0      0      0      0        0\n"
            "wlan1: 0000   35.  -60.  -256        0      0      0      0      0        0\n"
            "wlan2: 0000    0.  -90.  -256        0      0      0      0      0        0\n")
assert parse_wireless_bars(WIRELESS, "wlan0") == 4 and parse_wireless_bars(WIRELESS, "wlan1") == 2
assert parse_wireless_bars(WIRELESS, "wlan2") == 0 and parse_wireless_bars(WIRELESS, "wlan9") is None
assert iface_kind("wlan0") == "wifi" and iface_kind("eth0") == "ethernet" and iface_kind(None) is None

# 7) the run loop in --dry-run: a full frame, then 1 Hz clock regions pasted into the same PNG
with tempfile.TemporaryDirectory() as d:
    cfgp = Path(d) / "config.yaml"
    cfgp.write_text("display: {orientation: landscape}\ntimezone: America/Sao_Paulo\nweek_start: monday\ncalendars: []\n"
                    "layout: {status_bar: true, appearance: light}\n")
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    r = subprocess.run([sys.executable, "-m", "gcal.run", "--config", str(cfgp), "--dry-run", "--once",
                        "--now", "2026-12-02 09:41:07"], cwd=d, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-400:]
    out = Image.open(Path(d) / "out" / "dry_run.png")
    assert out.size == (480, 320)
    assert out.getpixel((200, 160)) == (246, 247, 250)                                         # light background
    clock_img, (cx, cy) = render_clock(datetime(2026, 12, 2, 9, 41, 7), "landscape", True, True, "month", "light", True)
    assert ImageChops.difference(out.crop((cx, cy, cx + clock_img.width, cy + clock_img.height)), clock_img).getbbox() is None
# 8) since v1.2.0 the status bar is ON by default: a config without `layout` draws it; `status_bar: false` hides it
with tempfile.TemporaryDirectory() as d:
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    base = "display: {orientation: landscape}\ntimezone: America/Sao_Paulo\nweek_start: monday\ncalendars: []\n"
    def run(extra):
        (Path(d) / "config.yaml").write_text(base + extra)
        r = subprocess.run([sys.executable, "-m", "gcal.run", "--config", str(Path(d) / "config.yaml"), "--dry-run", "--once",
                            "--now", "2026-12-02 09:41:07"], cwd=d, env=env, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr[-400:]
        return Image.open(Path(d) / "out" / "dry_run.png").convert("RGB")
    default, hidden = run(""), run("layout: {status_bar: false}\n")
    assert default.getpixel((2, 2)) == (24, 26, 36)                                           # the bar's background (card color)
    assert hidden.getpixel((2, 2)) == (14, 15, 20)                                            # plain background: no bar
print("ok")
