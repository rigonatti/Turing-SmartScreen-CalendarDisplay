# Gcal — calendar for the Turing Smart Screen 3.5"

Shows your **next appointments** and a **monthly calendar** on a Turing Smart Screen 3.5" (USB, rev. A) connected to a Raspberry Pi, with a **flashing alert** before each event and a **web page** to configure everything. Reads any number of Google Calendar / iCloud / ICS calendars (Fantastical users: it reads the accounts behind it).

| Landscape, list first | Portrait | Flash alert |
|---|---|---|
| ![landscape](docs/images/landscape.png) | ![portrait](docs/images/portrait.png) | ![alert](docs/images/alert.png) |

*(Images are renders with fake data; most hide the status bar to show the layouts, see [Status bar](#status-bar).)* Português: [README.pt-BR.md](README.pt-BR.md) · What's new: [CHANGELOG.md](CHANGELOG.md)

## Features
- 4 orientations; list/calendar position swappable; **event style**: a side color bar or a colored background per calendar (see [Event style](#event-style)).
- Multiple calendars/accounts merged and de-duplicated; recurring events, time zones, all-day events.
- **Google Calendar through the API** (OAuth, read-only) for calendars whose iCal feed only shows "Busy": real titles and several calendars per account (see [Google Calendar with full details](#google-calendar-with-full-details-oauth)).
- Rules to hide events (e.g. title "Busy" or a description like "Block time").
- Full-screen flash N minutes before (or at the start of) each event, with calendar name, title and time.
- Screen language: English (default) or Portuguese (pt-BR).
- **Weekly calendar view:** a one-row strip with the current week on top and the event list below (see [Weekly calendar view](#weekly-calendar-view)).
- **Agenda-only layout:** hide the monthly calendar and use the whole screen for the event list (see [Agenda-only layout](#agenda-only-layout)).
- **Clock with seconds** that follows the Pi's clock: if the seconds stop, the Pi (or the service) has hung (see [Clock with seconds](#clock-with-seconds)).
- **Status bar** (on by default, can be hidden): the Pi's IP address, the connection in use (Ethernet / Wi-Fi) with its status, and free disk space (see [Status bar](#status-bar)).
- **Light and dark appearance** (see [Appearance](#appearance-light--dark)).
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

## Clock with seconds
The clock shows the seconds in a smaller font right next to the minutes (`14:20 37`) and follows the Pi's own clock. Because a full frame takes about 2 s to reach the screen, the clock is **not** redrawn with the whole frame: Gcal sends only a tiny rectangle (about 10-14 KB instead of ~300 KB) once per second, aligned to the whole second. As a bonus it works as a **heartbeat**: **if the seconds stop moving, the Pi, the service or the screen link has hung.** Calendars are downloaded in a background thread, so a slow network never freezes the seconds. The seconds are always on; the rest of the screen is only redrawn when something visible changes.

## Status bar
The status bar is **on by default** (since v1.2.0): a thin bar (22 px high, 12 px text) reserved at the top of the screen. Set `layout.status_bar: false` (or untick **Show the status bar** on the web page) to hide it. It adapts to the available width in every orientation and shows:

- a colored **dot** with the connection in use, **Ethernet** or **Wi-Fi** (with signal bars and, when there is room, the network name);
- the Pi's **IP address**;
- the connection **status**: green = online, amber = linked but no internet, red = offline;
- the **free disk space** (`Disk 112 GB free (47%)`).

| Landscape (dark) | Portrait (light, Ethernet) |
|---|---|
| ![status bar landscape](docs/images/status-bar-landscape.png) | ![status bar portrait](docs/images/status-bar-portrait.png) |

The content below the bar is laid out in the remaining height, so everything still fits. Details are read on the Pi itself (`/proc/net`, `/sys/class/net`, and `iwgetid` or `nmcli` for the Wi-Fi name when installed) and refreshed in the background every 15 s. The internet check is a short TCP connection to `1.1.1.1` / `8.8.8.8`. No root is needed. On a computer that isn't a Pi (for example your Mac while developing) fewer fields may be available.

## Status panel
Optional (`status_panel.mode`, or **Status panel** on the settings page), off by default. It reads a `status.json` written by a separate collector ([pi-status-collector](https://github.com/rigonatti/pi-status-collector): the Pi's temperature/CPU/memory/disk plus VPS, services and backups from an Uptime Kuma status page) and shows it in one of two ways:

- `strip`: a thin strip at the bottom of the calendar screen with one colored dot per section (Pi, VPS, Backup, Services; green/amber/red). The calendar loses 20 px of height.
- `rotate`: status pages (Pi, VPS, Backup, Services) alternate with the calendar: the calendar for `calendar_seconds` (default 40), then each page for `page_seconds` (default 10). With `pin_on_problem` (default on), while something is **red** only the failing pages stay on screen until it is fixed. Event flash alerts always take priority.

If `status.json` is missing or older than 3 minutes, the screen says **No data** in red, so a stuck collector never looks green. The file path is `status_panel.file` in `config.yaml` (default `/DATA/AppData/pi-status-collector/data/status.json`); the mode and times are saved by the settings page.

## Appearance (light / dark)
`layout.appearance` (or **Appearance** on the web page) selects `dark` (default) or `light`. It recolors the whole screen — background, text, separators, calendar, status bar and the alert screens — while keeping the same layout.

| `dark` | `light` |
|---|---|
| ![dark](docs/images/appearance-dark.png) | ![light](docs/images/appearance-light.png) |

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
Open `http://<pi>:8080`. Configure calendars (add / remove / update URL, name, color, with a **Test** button), display mode, appearance (dark / light), status bar, event list theme, calendar view (month grid or weekly strip), whether to show the calendar, template (list/calendar position), event style, screen language and the flash alerts (on/off, when, duration, second flash). A preview updates as you change options.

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

**If a calendar only shows "Busy"** (Google's public iCal address, or no secret address available because the calendar is only shared as free/busy or the Workspace admin disabled it), the feed doesn't contain titles, so no ICS reader can show them. Use the Google API source below.

## Google Calendar with full details (OAuth)
`type: google` reads the calendar through the official **Google Calendar API** with read-only access: real **titles**, all-day events, and **every calendar** of an account (`calendars: all` = the ones ticked in Google Calendar, or a list of ids). Events you declined and cancelled ones are skipped; the `ignore` rules still apply. Nothing becomes public. It uses only the standard library (no extra packages on the Pi).

**One-time setup** (about 10 minutes, on a computer with a browser, e.g. your Mac):

1. In the [Google Cloud Console](https://console.cloud.google.com/) create a project (any name) and enable the **Google Calendar API** (APIs & Services → Library).
2. Configure the **OAuth consent screen** (Google Auth Platform → Audience). If the account belongs to a **Google Workspace** organization choose **Internal** (tokens never expire). Otherwise choose **External**, add yourself as a *test user* and then press **Publish app** — in "Testing" mode Google expires the token after 7 days. The "unverified app" warning that follows is expected for a personal app: *Advanced → Go to … (unsafe)*.
3. Credentials → **Create credentials → OAuth client ID → Application type: Desktop app**, then **Download JSON** and save it as `google-client.json` in the project folder (it is git-ignored).
4. In `config.yaml` replace the ICS entry of that calendar with a Google one (see [config.example.yaml](config.example.yaml)):
   ```yaml
   calendars:
     - {name: Personal, type: google, calendars: all, color: "#A142F4"}
   ```
   If you have ever saved from the settings page, the calendar list lives in `settings.json` (it **overrides** `config.yaml`): change the entry there instead.
5. Authorize once; a browser opens, you sign in and approve **read-only** access:
   ```bash
   .venv/bin/python -m gcal.auth --calendar Personal
   ```
   It writes `google-token-personal.json` (mode 600, git-ignored).
6. Copy the token (and your `config.yaml`) to the Pi, next to its `config.yaml`:
   ```bash
   scp google-token-personal.json pi@<pi>:~/Turing-SmartScreen-CalendarDisplay/
   ```
   `gcal` picks it up at the next download (at most `refresh.events_minutes` later) — or run `sudo systemctl restart gcal`.

On the settings page a Google account appears as a row whose URL field is disabled ("Google account (OAuth)"); you can still rename it, change its color and press **Test** (it makes a real API call and shows how many events came back). To add or re-authorize an account use `gcal.auth`. To revoke access: [myaccount.google.com/permissions](https://myaccount.google.com/permissions) and delete the token file. `google-client.json` and the token only allow **reading** your calendars; keep them private like any credential.

## Configuration reference
`config.yaml` (see [config.example.yaml](config.example.yaml)); keys marked ⚙ can also be changed on the web page.

| Key | Default | Description |
|---|---|---|
| `display.orientation` ⚙ | `portrait` | `portrait`, `landscape`, `reverse_portrait`, `reverse_landscape` (use a reverse one if the picture is upside down) |
| `display.brightness` | `25` | 0–100 |
| `display.com_port` | `AUTO` | serial device path or `AUTO` |
| `display.lib_path` | `~/turing-smart-screen-python` | where the screen library is cloned |
| `display.reset_on_start` | `false` | reset the screen at start (+5 s) |
| `layout.appearance` ⚙ | `dark` | `dark` or `light` ([Appearance](#appearance-light--dark)) |
| `layout.status_bar` ⚙ | `true` | thin top bar with IP, connection (Ethernet / Wi-Fi) + status and free disk ([Status bar](#status-bar)) |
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
| `calendars[].type` | `ics` | `ics` (iCal URL) or `google` (Google Calendar API, OAuth — see [above](#google-calendar-with-full-details-oauth)) |
| `calendars[].url` ⚙ | – | `https://` or `webcal://` ICS URL (only for `ics`) |
| `calendars[].calendars` | `primary` | only for `google`: `primary`, `all` (calendars ticked in Google Calendar) or a list of calendar ids |
| `calendars[].token_file` | `google-token-<name>.json` | only for `google`: token written by `gcal.auth`, relative to the config file |
| `google.client_file` | `google-client.json` | OAuth client JSON from Google Cloud, used by `gcal.auth` |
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
| The seconds stopped moving | the Pi, the `gcal` service or the screen link hung: check `systemctl status gcal` and `journalctl -u gcal -f` |
| Status bar shows no Wi-Fi name | install `wireless-tools` (`iwgetid`) or use NetworkManager (`nmcli`); the name is optional |
| Two programs fight over the screen | stop the other service; keep `Conflicts=` in `gcal.service` |

## How it works
`sources.py` downloads ICS feeds (with per-calendar cache and fallback), expands recurrences, converts time zones, filters and de-duplicates. `render.py` draws the whole 320×480 / 480×320 frame with Pillow; `display.py` sends it with the library's `LcdCommRevA.DisplayPILImage`. `run.py` redraws the full frame only when something visible changes (the serial link is slow), updates just the clock region every second, downloads calendars and reads the system status in background threads, shows alerts, and reloads `config.yaml`/`settings.json` when they change. `web.py` is a dependency-free HTTP server for the settings page.

## Development
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_sources.py && .venv/bin/python tests/test_alerts.py && .venv/bin/python tests/test_web.py
.venv/bin/python tests/preview.py        # PNG previews in out/ (fake data)
.venv/bin/python tests/hw_alert_test.py  # on the Pi, monitor stopped: sends 8 alert frames and times them
```
Adding a theme: write a `_agenda_<name>(draw, box, now, events, n, S, event_bg)` function in `gcal/render.py`, register it in `AGENDAS` and `THEMES`.
Roadmap ideas: CalDAV source, more screen revisions, more languages, 12-hour clock.

## License
Copyright (C) 2026 [Thiago Rigonatti](https://www.rigonatti.com) · [github.com/rigonatti](https://github.com/rigonatti)

Gcal is free software: you can redistribute it and/or modify it under the terms of the **GNU General Public License v3.0 or later** (see [LICENSE](LICENSE)). It comes without any warranty. It imports the GPL-3.0 library *turing-smart-screen-python* at run time, which is why it uses the same license.

## Credits
Screen protocol: [turing-smart-screen-python](https://github.com/mathoudebine/turing-smart-screen-python) (GPL-3.0). Fonts: Roboto (Apache-2.0).
