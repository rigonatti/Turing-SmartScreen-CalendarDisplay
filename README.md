# Gcal — calendar for the Turing Smart Screen 3.5"

Shows your **next appointments** and a **monthly calendar** on a Turing Smart Screen 3.5" (USB, rev. A) connected to a Raspberry Pi, with a **flashing alert** before each event and a **web page** to configure everything. Reads any number of Google Calendar / iCloud / ICS calendars (Fantastical users: it reads the accounts behind it).

| Landscape, list first | Portrait | Flash alert |
|---|---|---|
| ![landscape](docs/images/landscape.png) | ![portrait](docs/images/portrait.png) | ![alert](docs/images/alert.png) |

*(Images are renders with fake data.)* Português: [README.pt-BR.md](README.pt-BR.md)

## Features
- 4 orientations; list/calendar position swappable; **event style**: a side color bar or a colored background per calendar (see [Event style](#event-style)).
- Multiple calendars/accounts merged and de-duplicated; recurring events, time zones, all-day events.
- Rules to hide events (e.g. title "Busy" or a description like "Block time").
- Full-screen flash N minutes before (or at the start of) each event, with calendar name, title and time.
- Screen language: English (default) or Portuguese (pt-BR).
- **Weekly calendar view:** a one-row strip with the current week on top and the event list below (see [Weekly calendar view](#weekly-calendar-view)).
- **Agenda-only layout:** hide the monthly calendar and use the whole screen for the event list (see [Agenda-only layout](#agenda-only-layout)).
- **Flash alerts:** a first flash N minutes before the event and an optional **second flash** exactly at event time (see [Flash alerts](#flash-alerts)).
- Two event-list themes: **Default**, and **Rigonatti Theme** (see [Themes](#themes)).
- Settings web page (English/Portuguese) with live preview; changes apply to the screen in seconds, no restart.
- Calendar data is cached, so the screen keeps working when the network is down.

## Themes
`layout.theme` (or **Event list theme** on the web page) selects how the event list is drawn. The calendar grid, header, alerts and every other option work with both.

| `default` | `rigonatti` ("Rigonatti Theme") |
|---|---|
| ![default](docs/images/landscape-calendar-first.png) | ![rigonatti](docs/images/theme-rigonatti-landscape.png) |

**Rigonatti Theme:** each event shows its **start time in a big font at the top-left**, with the **calendar name right below it**; the title sits to the right (up to two lines). A **separator with a day label** (Today / Tomorrow / weekday + date) divides the events of different days, and the list shows as many events as fit the available height. An event in progress shows "Now · until HH:MM". All-day events show "All day" instead of a time. With `layout.event_background: true` rows are filled with the calendar color:

![rigonatti with colored rows](docs/images/theme-rigonatti-landscape-bg.png)

## Flash alerts
The screen flashes full-screen in the event's calendar color, showing the calendar name, the title and the start time.

- **First flash** (`alerts.minutes_before`, default `5`): *at event time*, 1, 5 or 10 minutes before, or any number of minutes (or a list). It lasts `alerts.flash_seconds` (default 3 s).
- **Second flash** (`alerts.second_flash`, default off): an extra flash that **always lasts 3 s** exactly when the event starts, with "Starting now". It is meant to be used together with an earlier first flash (for example 5 minutes before).
- The two options **exclude each other**: if the first flash is set to *at event time* (`0`), the second flash is disabled; and while the second flash is on, *at event time* can't be chosen for the first one. The settings page enforces this, and the configuration file follows the same rule (the second flash is ignored if `minutes_before` includes `0`).

| First flash (5 min before) | Second flash (at event time) |
|---|---|
| ![first flash](docs/images/alert.png) | ![second flash](docs/images/alert-now.png) |

## Event style
`layout.event_background` (or **Event style** on the web page) chooses how an event shows its calendar color. It works with both themes and every layout.

| `false` — Side color bar | `true` — Colored background |
|---|---|
| ![side bar](docs/images/style-bar.png) | ![colored background](docs/images/style-background.png) |

## Weekly calendar view
Set `layout.calendar_view: week` (or **Calendar view → Weekly strip** on the web page) to replace the month grid with a compact **one-row calendar of the current week** at the top, with the event list below it. Each day shows its weekday and number, today is highlighted and days with events get colored dots. The week starts on `week_start`. It works with both themes, both event styles and every orientation. In this view `layout.agenda_first` and `layout.show_calendar` have no effect (the strip is always on top), and the settings page switches **Show the monthly calendar** off and disables it while **Weekly strip** is selected.

| Landscape (Rigonatti Theme) | Portrait (default theme, colored background) |
|---|---|
| ![weekly landscape](docs/images/weekly-landscape.png) | ![weekly portrait](docs/images/weekly-portrait.png) |

## Agenda-only layout
Set `layout.show_calendar: false` (or untick **Show the monthly calendar** on the web page) to hide the month grid. The header (clock and date) stays on top and the event list uses the rest of the screen: more events fit, and titles get more room. It works with both themes, every orientation and the colored rows; `layout.agenda_first` has no effect in this mode. It applies to the monthly view (`layout.calendar_view: month`); the weekly strip always shows its own calendar row.

| Landscape (Rigonatti Theme) | Portrait (default theme) |
|---|---|
| ![agenda-only landscape](docs/images/agenda-only-landscape.png) | ![agenda-only portrait](docs/images/agenda-only-portrait.png) |

## Requirements
- Turing Smart Screen 3.5" **rev. A** (USB serial id `USB35INCHIPS` / `USB35INCHIPSV2`). Other revisions are not supported by this project's driver code.
- Raspberry Pi (tested on a Pi 5, Raspberry Pi OS, Python 3.11) or any Linux/macOS machine with the screen on USB.
- The [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) library cloned on the machine. Gcal only *imports* it for the serial protocol.
- Calendars exposed as ICS URLs (see [Getting your calendar URLs](#getting-your-calendar-urls)).

## Install
```bash
# 1. the screen library
git clone https://github.com/mathoudebine/turing-smart-screen-python ~/turing-smart-screen-python

# 2. Gcal
git clone https://github.com/rigonatti/Turing-SmartScreen-CalendarDisplay.git ~/Turing-SmartScreen-CalendarDisplay
cd ~/Turing-SmartScreen-CalendarDisplay
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# 3. configuration (holds secret URLs; git-ignored, keep it private)
cp config.example.yaml config.yaml && chmod 600 config.yaml
nano config.yaml        # calendars, lib_path, com_port, web.password
```
Your user needs access to the serial device (`sudo usermod -aG dialout $USER`, then log in again).
Prefer a stable device path in `display.com_port`, e.g. `ls /dev/serial/by-id/`.

### Try it
Stop whatever already drives the screen (the official system monitor, for example) — only one process can own the serial port — then:
```bash
.venv/bin/python -m gcal.run --once          # draw once and exit
.venv/bin/python -m gcal.run --dry-run --once   # no hardware: writes out/dry_run.png
```
If the screen stays dark, set `display.reset_on_start: true`. (Gcal sends *screen on* at start, because the official monitor turns it off when it stops.)

### Run as services
```bash
# edit User= and the paths inside both files first; in gcal.service, Conflicts=/After= name the
# service you want stopped (e.g. your system monitor) — change it or remove it
sudo cp deploy/gcal.service deploy/gcal-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now gcal gcal-web
journalctl -u gcal -f
```
To go back to your previous screen program: `sudo systemctl disable --now gcal && sudo systemctl start <your-service>`.

## Settings web page
Open `http://<pi>:8080`. Configure calendars (add / remove / update URL, name, color, with a **Test** button), display mode, event list theme, calendar view (month grid or weekly strip), whether to show the calendar, template (list/calendar position), event style, screen language and the flash alerts (on/off, when, duration, second flash). A preview updates as you change options.

- Choices are saved to `settings.json` next to `config.yaml` (git-ignored, mode 600) and **override** the same keys in `config.yaml`. The `gcal` service reloads it automatically.
- Saved calendar URLs are never sent back to the browser (secret tokens are masked). Leave a URL field empty to keep the current one.
- **Set `web.password`** (HTTP Basic, any user name). The page uses plain HTTP: keep it on a trusted network/VPN, or put it behind a TLS reverse proxy.
- The page language (English default / Português) is chosen in the top-right selector and remembered by the browser; the *screen* language is a separate setting.

## Getting your calendar URLs
- **Google Calendar:** Settings → your calendar → *Integrate calendar* → **Secret address in iCal format**. It ends in `basic.ics` and contains a private token: treat it like a password (you can reset it there). Google Workspace admins can disable this option.
- **Public Google calendars:** `https://calendar.google.com/calendar/ical/<address>/public/basic.ics`.
- **iCloud:** share the calendar as public and use the `webcal://` link (`https://` is also fine).
- **Fantastical** is a client: use the ICS URL of the underlying Google/iCloud account.
Page URLs such as `calendar.google.com/calendar/embed?src=...` are **not** ICS feeds.

## Configuration reference
`config.yaml` (see [config.example.yaml](config.example.yaml)); keys marked ⚙ can also be changed on the web page.

| Key | Default | Description |
|---|---|---|
| `display.orientation` ⚙ | `portrait` | `portrait`, `landscape`, `reverse_portrait`, `reverse_landscape` (use a reverse one if the picture is upside down) |
| `display.brightness` | `25` | 0–100 |
| `display.com_port` | `AUTO` | serial device path or `AUTO` |
| `display.lib_path` | `~/turing-smart-screen-python` | where the screen library is cloned |
| `display.reset_on_start` | `false` | reset the screen at start (+5 s) |
| `layout.theme` ⚙ | `default` | event list style: `default` or `rigonatti` ([Themes](#themes)) |
| `layout.calendar_view` ⚙ | `month` | `month`: monthly grid; `week`: one-row current-week strip with the list below ([Weekly calendar view](#weekly-calendar-view)) |
| `layout.show_calendar` ⚙ | `true` | `false` = event list only, no monthly calendar; only for `calendar_view: month` ([Agenda-only layout](#agenda-only-layout)) |
| `layout.agenda_first` ⚙ | `true` | portrait: list on top; landscape: list on the left. `false` swaps |
| `layout.event_background` ⚙ | `false` | `false`: thin calendar-colored bar on the side; `true`: whole row filled with the calendar color ([Event style](#event-style)) |
| `locale` ⚙ | `en` | screen language: `en`, `pt-BR` |
| `timezone` | `America/Sao_Paulo` | IANA zone used to display events |
| `week_start` | `monday` | `monday` or `sunday` |
| `refresh.events_minutes` | `5` | calendar download interval |
| `alerts.enabled` ⚙ | `true` | flash before events |
| `alerts.minutes_before` ⚙ | `5` | number or list; `0` = at event start; `[10, 5]` alerts twice |
| `alerts.second_flash` ⚙ | `false` | extra 3 s flash exactly at event time; disabled when `minutes_before` includes `0` ([Flash alerts](#flash-alerts)) |
| `alerts.flash_seconds` ⚙ | `3` | duration of the first flash |
| `alerts.blink_interval` | `0` | minimum seconds per frame (a frame already takes ~2 s over USB serial) |
| `alerts.only_calendars` | `[]` | restrict alerts to these calendar names |
| `ignore.description_contains` / `title_contains` / `title_equals` | `[]` | hide matching events (case/accent-insensitive); also valid inside a calendar entry |
| `calendars[].name` ⚙ | – | unique name (shown on the alert) |
| `calendars[].type` | `ics` | only `ics` for now |
| `calendars[].url` ⚙ | – | `https://` or `webcal://` ICS URL |
| `calendars[].color` ⚙ | `#4285F4` | `#rrggbb` |
| `web.host` / `web.port` / `web.password` | `0.0.0.0` / `8080` / empty | settings page |

**Command line**
```
python -m gcal.run  [--config FILE] [--once] [--dry-run] [--orientation O] [--now "YYYY-MM-DD HH:MM:SS"]
python -m gcal.web  [--config FILE] [--host H] [--port P]
python -m gcal      [--config FILE] [--orientation O] [--out FILE.png]   # one preview PNG with real data
```
`--orientation` pins the orientation (ignores the settings page). `--now` simulates the clock with `--dry-run` (handy to see an alert).

## Troubleshooting
| Symptom | Try |
|---|---|
| Screen dark after stopping the official monitor | update Gcal (it sends *screen on*); else `display.reset_on_start: true` |
| `Permission denied` on the serial port | add your user to `dialout`; log in again |
| library not found | fix `display.lib_path` |
| Picture upside down | use `reverse_landscape` / `reverse_portrait` |
| No events | use **Test** on the web page; check the URL is a real `.ics` feed; Google may lag a few hours |
| Blink looks slow | each full-screen frame takes ~2 s over the screen's serial link; a 3 s flash shows 1–2 flashes |
| Two programs fight over the screen | stop the other service; keep `Conflicts=` in `gcal.service` |

## How it works
`sources.py` downloads ICS feeds (with per-calendar cache and fallback), expands recurrences, converts time zones, filters and de-duplicates. `render.py` draws the whole 320×480 / 480×320 frame with Pillow; `display.py` sends it with the library's `LcdCommRevA.DisplayPILImage`. `run.py` redraws when something changes (the serial link is slow), shows alerts, and reloads `config.yaml`/`settings.json` when they change. `web.py` is a dependency-free HTTP server for the settings page.

## Development
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_sources.py && .venv/bin/python tests/test_alerts.py && .venv/bin/python tests/test_web.py
.venv/bin/python tests/preview.py        # PNG previews in out/ (fake data)
.venv/bin/python tests/hw_alert_test.py  # on the Pi, monitor stopped: sends 8 alert frames and times them
```
Adding a theme: write a `_agenda_<name>(draw, box, now, events, n, S, event_bg)` function in `gcal/render.py`, register it in `AGENDAS` and `THEMES`.
Roadmap ideas: Google OAuth/CalDAV sources, more screen revisions, more languages, 12-hour clock.

## License
Copyright (C) 2026 [Thiago Rigonatti](https://www.rigonatti.com) · [github.com/rigonatti](https://github.com/rigonatti)

Gcal is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License v3.0 or later** (see [LICENSE](LICENSE)). It comes without any warranty. It imports the GPL-3.0 library *turing-smart-screen-python* at run time, which is why it uses the same license.

## Credits
Screen protocol: [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) (GPL-3.0). Fonts: Roboto (Apache-2.0).
