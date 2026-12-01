# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Renderer: builds the display image with Pillow (no hardware needed)."""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
SIZES = {"portrait": (320, 480), "landscape": (480, 320)}
# the screen library rotates via SetOrientation; here we only pick the layout
LAYOUT_OF = {"portrait": "portrait", "reverse_portrait": "portrait",
             "landscape": "landscape", "reverse_landscape": "landscape"}

STRINGS = {
    "en": {
        "months": ["January", "February", "March", "April", "May", "June", "July", "August",
                   "September", "October", "November", "December"],
        "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "days_short": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
        "date": "{month} {day}", "today": "Today", "tomorrow": "Tomorrow", "all_day": "All day",
        "now_until": "Now · until {t}", "none": "No events", "event": "Event",
        "in_min": "in {n} min", "in_lt1": "in less than 1 min", "starting": "Starting now",
    },
    "pt-BR": {
        "months": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
                   "agosto", "setembro", "outubro", "novembro", "dezembro"],
        "days": ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"],
        "days_short": ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"],
        "date": "{day} de {month}", "today": "Hoje", "tomorrow": "Amanhã", "all_day": "Dia todo",
        "now_until": "Agora · até {t}", "none": "Sem compromissos", "event": "Compromisso",
        "in_min": "em {n} min", "in_lt1": "em menos de 1 min", "starting": "Começando agora",
    },
}
LOCALES = list(STRINGS)


def _S(locale: str) -> dict:
    return STRINGS.get(locale, STRINGS["en"])


BG = (14, 15, 20)
FG = (236, 238, 242)
DIM = (126, 132, 146)
LINE = (38, 41, 52)
ACCENT = (255, 96, 82)
CARD = (24, 26, 36)
CALENDAR_VIEWS = ["month", "week"]


@dataclass
class Event:
    title: str
    start: datetime          # naive, local time
    end: datetime
    color: str = "#4285F4"
    all_day: bool = False
    calendar: str = ""


def _font(bold: bool, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / ("Roboto-Bold.ttf" if bold else "Roboto-Regular.ttf")), size)


def _rgb(hexcolor: str) -> tuple[int, int, int]:
    h = hexcolor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _fit(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def _days_with_events(events: list[Event]) -> dict[date, list[str]]:
    out: dict[date, list[str]] = {}
    for e in events:
        d = e.start.date()
        last = (e.end - timedelta(seconds=1)).date() if e.all_day else e.end.date()
        while d <= max(last, e.start.date()):
            cols = out.setdefault(d, [])
            if e.color not in cols:
                cols.append(e.color)
            d += timedelta(days=1)
    return out


def _header(draw, box, now: datetime, big: bool, S: dict):
    x0, y0, x1, y1 = box
    draw.text((x0 + 12, y0 + 6), f"{now:%H:%M}", font=_font(True, 38 if big else 34), fill=FG)
    draw.text((x1 - 12, y0 + 10), S["days"][now.weekday()].capitalize(), font=_font(True, 17), fill=ACCENT, anchor="ra")
    draw.text((x1 - 12, y0 + 31), S["date"].format(day=now.day, month=S["months"][now.month - 1]), font=_font(False, 14), fill=DIM, anchor="ra")


def _month(draw, box, now: datetime, events: list[Event], week_start: int, S: dict):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    draw.text((x0 + 12, y0), f"{S['months'][now.month - 1].capitalize()} {now.year}", font=_font(True, 16), fill=FG)
    top = y0 + 26
    colw = (w - 8) / 7
    order = [(week_start + i) % 7 for i in range(7)]
    for i, wd in enumerate(order):
        cx = x0 + 4 + colw * (i + .5)
        draw.text((cx, top), S["days_short"][wd][:3], font=_font(False, 11),
                  fill=ACCENT if wd == 6 else DIM, anchor="ma")
    cal = calendar.Calendar(firstweekday=week_start)
    weeks = cal.monthdatescalendar(now.year, now.month)
    gy = top + 18
    rowh = (y1 - gy) / 6
    marks = _days_with_events(events)
    for r, week in enumerate(weeks):
        for c, d in enumerate(week):
            cx = x0 + 4 + colw * (c + .5)
            cy = gy + rowh * r + rowh * .42
            inmonth = d.month == now.month
            if d == now.date():
                rad = min(colw, rowh) * .38
                draw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=ACCENT)
                col = (255, 255, 255)
            else:
                col = FG if inmonth else (68, 72, 84)
                if inmonth and d.weekday() == 6:
                    col = (255, 140, 130)
            draw.text((cx, cy), str(d.day), font=_font(d == now.date(), 14), fill=col, anchor="mm")
            dots = marks.get(d, [])[:3]
            if dots and inmonth:
                dy = cy + rowh * .36
                sx = cx - (len(dots) - 1) * 3.5
                for k, hexc in enumerate(dots):
                    px = sx + k * 7
                    draw.ellipse((px - 2, dy - 2, px + 2, dy + 2), fill=_rgb(hexc))


def _week(draw, box, now: datetime, events: list[Event], week_start: int, S: dict):
    """One-row calendar of the current week: weekday, day number, colored dots for days with events."""
    x0, y0, x1, y1 = box
    gap = 4
    cw = (x1 - x0 - 16 - gap * 6) / 7
    marks = _days_with_events(events)
    today = now.date()
    first = today - timedelta(days=(today.weekday() - week_start) % 7)
    for i in range(7):
        d = first + timedelta(days=i)
        cx0 = x0 + 8 + i * (cw + gap)
        cx = cx0 + cw / 2
        is_today = d == today
        draw.rounded_rectangle((cx0, y0, cx0 + cw, y1), radius=10, fill=ACCENT if is_today else CARD)
        label = (255, 255, 255) if is_today else (ACCENT if d.weekday() == 6 else DIM)
        num = (255, 255, 255) if is_today else (FG if d > today else (104, 108, 122))
        draw.text((cx, y0 + 7), S["days_short"][d.weekday()][:3], font=_font(False, 11), fill=label, anchor="mt")
        draw.text((cx, y0 + (y1 - y0) * 0.5), str(d.day), font=_font(True, 20), fill=num, anchor="mm")
        dots = marks.get(d, [])[:3]
        dy = y1 - 10
        sx = cx - (len(dots) - 1) * 4
        for k, hexc in enumerate(dots):
            px = sx + k * 8
            draw.ellipse((px - 3, dy - 3, px + 3, dy + 3), fill=_rgb(hexc),
                         outline=(255, 255, 255) if is_today else None)


def _day_label(d: date, today: date, S: dict) -> str:
    if d == today:
        return S["today"]
    if d == today + timedelta(days=1):
        return S["tomorrow"]
    return f"{S['days_short'][d.weekday()].capitalize()} {d.day:02d}"


def _text_on(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """white or near-black, depending on the background brightness."""
    r, g, b = color
    return (20, 22, 28) if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else (255, 255, 255)


def _agenda(draw, box, now: datetime, events: list[Event], n: int, S: dict, event_bg: bool = False):
    x0, y0, x1, y1 = box
    upcoming = sorted((e for e in events if e.end > now), key=lambda e: (e.start, e.title))[:n]
    if not upcoming:
        draw.text(((x0 + x1) / 2, (y0 + y1) / 2), S["none"], font=_font(False, 16), fill=DIM, anchor="mm")
        return
    rowh = (y1 - y0) / n
    for i, e in enumerate(upcoming):
        y = y0 + rowh * i
        col = _rgb(e.color)
        in_progress = e.start <= now < e.end and not e.all_day
        if e.all_day:
            when = S["all_day"]
        elif in_progress:
            when = S["now_until"].format(t=f"{e.end:%H:%M}")
        else:
            when = f"{e.start:%H:%M}"
        label = _day_label(e.start.date(), now.date(), S)
        sub = when if in_progress else f"{label} · {when}"
        if event_bg:
            draw.rounded_rectangle((x0 + 8, y + 2, x1 - 8, y + rowh - 3), radius=8, fill=col)
            tc = _text_on(col)
            sc = tc
            tx, ty = x0 + 18, y + 6
        else:
            draw.rounded_rectangle((x0 + 12, y + 6, x0 + 16, y + rowh - 6), radius=2, fill=col)
            tc, sc = FG, (ACCENT if in_progress else DIM)
            tx, ty = x0 + 26, y + 8
        maxw = x1 - tx - 12
        draw.text((tx, ty), _fit(draw, e.title, _font(True, 15), maxw), font=_font(True, 15), fill=tc)
        draw.text((tx, ty + 20), sub, font=_font(in_progress and event_bg, 12), fill=sc)


THEMES = ["default", "rigonatti"]
ROW_H, HEAD_H = 46, 20          # "rigonatti" theme: event row / day-header heights


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))  # type: ignore[return-value]


def _agenda_rigonatti(draw, box, now: datetime, events: list[Event], n: int, S: dict, event_bg: bool = False):
    """"Rigonatti Theme": big start time at the top-left of each event with the calendar name under it,
    title on the right, and a separator/header between days (Today, Tomorrow, later days)."""
    x0, y0, x1, y1 = box
    upcoming = sorted((e for e in events if e.end > now), key=lambda e: (e.start, e.title))
    if not upcoming:
        draw.text(((x0 + x1) / 2, (y0 + y1) / 2), S["none"], font=_font(False, 16), fill=DIM, anchor="mm")
        return
    tcol_w = 74                                              # left column: time + calendar name
    y, last_day = y0, None
    for e in upcoming:
        day = max(e.start.date(), now.date())                # events already in progress belong to today
        need = ROW_H + (HEAD_H if day != last_day else 0)
        if y + need > y1 + 1:
            break
        if day != last_day:                                  # separator + day label
            label = _day_label(day, now.date(), S).upper()
            f = _font(True, 11)
            draw.text((x0 + 14, y + HEAD_H / 2), label, font=f, fill=ACCENT if day == now.date() else DIM, anchor="lm")
            lx = x0 + 14 + draw.textlength(label, font=f) + 8
            draw.line((lx, y + HEAD_H / 2, x1 - 12, y + HEAD_H / 2), fill=LINE, width=1)
            y += HEAD_H
            last_day = day
        col = _rgb(e.color)
        in_progress = e.start <= now < e.end and not e.all_day
        if event_bg:
            draw.rounded_rectangle((x0 + 8, y + 1, x1 - 8, y + ROW_H - 3), radius=8, fill=col)
            tc = _text_on(col)
            sc = _mix(tc, col, 0.25)                          # slightly softer secondary text
            tx = x0 + 18
        else:
            draw.rounded_rectangle((x0 + 12, y + 4, x0 + 15, y + ROW_H - 6), radius=2, fill=col)
            tc, sc = FG, DIM
            tx = x0 + 24
        when = S["all_day"] if e.all_day else f"{e.start:%H:%M}"
        draw.text((tx, y + 3), when, font=_font(True, 13 if e.all_day else 22), fill=tc)
        draw.text((tx, y + 29), _fit(draw, e.calendar or "", _font(False, 11), tcol_w - 6), font=_font(False, 11), fill=sc)
        title_x = tx + tcol_w
        maxw = x1 - title_x - 14
        if in_progress:                                       # title on one line + accent "Now · until"
            draw.text((title_x, y + 5), _fit(draw, e.title, _font(True, 15), maxw), font=_font(True, 15), fill=tc)
            draw.text((title_x, y + 25), S["now_until"].format(t=f"{e.end:%H:%M}"), font=_font(True, 12),
                      fill=tc if event_bg else ACCENT)
        else:
            lines, fits = _wrap(draw, e.title, 15, maxw, 2)
            lines = lines[:2]
            if not fits and lines:
                lines[-1] = _fit(draw, lines[-1] + "…", _font(True, 15), maxw)
            for i, ln in enumerate(lines):
                draw.text((title_x, y + 5 + i * 18), ln, font=_font(True, 15), fill=tc)
        y += ROW_H


AGENDAS = {"default": _agenda, "rigonatti": _agenda_rigonatti}


def render(events: list[Event], now: datetime, orientation: str = "portrait", week_start: int = 0,
           agenda_first: bool = True, event_background: bool = False, locale: str = "en",
           theme: str = "default", show_calendar: bool = True, calendar_view: str = "month") -> Image.Image:
    """agenda_first: portrait -> list on top, month below; landscape -> list on the left, month on the right.
    False swaps them (month first). show_calendar=False draws only the header and the event list (full screen).
    calendar_view="week" replaces the month grid with a one-row week strip at the top, the event list below; it takes
    precedence over show_calendar (which only matters for the month view)."""
    layout = LAYOUT_OF[orientation]
    S = _S(locale)
    agenda = AGENDAS.get(theme, _agenda)
    img = Image.new("RGB", SIZES[layout], BG)
    d = ImageDraw.Draw(img)
    if calendar_view == "week":                             # week strip on top, event list below (ignores show_calendar)
        if layout == "portrait":
            _header(d, (0, 0, 320, 62), now, big=True, S=S)
            _week(d, (0, 66, 320, 146), now, events, week_start, S)
            agenda(d, (0, 154, 320, 478), now, events, 6, S, event_background)
        else:
            _header(d, (0, 0, 480, 48), now, big=False, S=S)
            _week(d, (0, 52, 480, 118), now, events, week_start, S)
            agenda(d, (0, 124, 480, 316), now, events, 3, S, event_background)
    elif not show_calendar:                                 # agenda-only (month view with the calendar hidden): header + list over the whole screen
        if layout == "portrait":
            _header(d, (0, 0, 320, 62), now, big=True, S=S)
            agenda(d, (0, 66, 320, 478), now, events, 8, S, event_background)
        else:
            _header(d, (0, 0, 480, 54), now, big=False, S=S)
            agenda(d, (0, 58, 480, 316), now, events, 5, S, event_background)
    elif layout == "portrait":
        _header(d, (0, 0, 320, 62), now, big=True, S=S)
        if agenda_first:
            agenda(d, (0, 64, 320, 262), now, events, 4, S, event_background)
            d.line((12, 266, 308, 266), fill=LINE, width=1)
            _month(d, (0, 270, 320, 480), now, events, week_start, S)
        else:
            _month(d, (0, 62, 320, 292), now, events, week_start, S)
            d.line((12, 292, 308, 292), fill=LINE, width=1)
            agenda(d, (0, 296, 320, 480), now, events, 4, S, event_background)
    else:
        left, right = ((0, 8, 236, 316), (244, 0, 480, 320)) if agenda_first else ((0, 0, 236, 320), (244, 8, 480, 316))
        a_box, m_box = (left, right) if agenda_first else (right, left)
        _header(d, (m_box[0], 0, m_box[2], 54), now, big=False, S=S)
        _month(d, (m_box[0], 54, m_box[2], 320), now, events, week_start, S)
        d.line((240, 12, 240, 308), fill=LINE, width=1)
        agenda(d, a_box, now, events, 5, S, event_background)
    return img


def _wrap(draw, text: str, size: int, max_w: int, max_lines: int) -> tuple[list[str], bool]:
    font = _font(True, size)
    lines: list[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    fits = len(lines) <= max_lines and all(draw.textlength(l, font=font) <= max_w for l in lines)
    return lines, fits


def render_alert(event: Event, now: datetime, orientation: str = "portrait", phase: int = 0,
                 locale: str = "en") -> Image.Image:
    """Full-screen alert. phase 0: calendar-colored background; phase 1: dark background with colored border/text (blink)."""
    layout = LAYOUT_OF[orientation]
    S = _S(locale)
    w, h = SIZES[layout]
    col = _rgb(event.color)
    bg, fg = (col, _text_on(col)) if phase == 0 else (BG, col)
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    if phase == 1:
        d.rectangle((0, 0, w - 1, h - 1), outline=col, width=8)
    pad = 24
    max_w = w - 2 * pad
    cal = (event.calendar or S["event"]).upper()
    d.text((w / 2, h * 0.09), _fit(d, cal, _font(True, 18), max_w), font=_font(True, 18), fill=fg, anchor="mt")
    # title: largest font that fits in up to 3 lines; otherwise truncate at the smallest
    land = layout == "landscape"
    sizes = (28, 24, 20) if land else (36, 32, 28, 24, 20)
    for size in sizes:
        lines, fits = _wrap(d, event.title, size, max_w, 3)
        if fits:
            break
    lines = lines[:3]
    if not fits and lines:
        lines[-1] = _fit(d, lines[-1] + "…", _font(True, size), max_w)
    lh = size * 1.25
    y = h * (0.40 if land else 0.45) - lh * len(lines) / 2
    for i, ln in enumerate(lines):
        d.text((w / 2, y + i * lh), ln, font=_font(True, size), fill=fg, anchor="mt")
    ty, tsize = (h * 0.64, 52) if land else (h * 0.70, 64)
    d.text((w / 2, ty), f"{event.start:%H:%M}", font=_font(True, tsize), fill=fg, anchor="mt")
    secs = (event.start - now).total_seconds()
    left = S["starting"] if secs <= 0 else S["in_lt1"] if secs < 60 else S["in_min"].format(n=int((secs + 59) // 60))
    d.text((w / 2, ty + tsize + 14), left, font=_font(False, 20), fill=fg, anchor="mt")
    return img
