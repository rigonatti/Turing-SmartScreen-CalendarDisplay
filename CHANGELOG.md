# Changelog

All notable changes to Gcal. Dates are YYYY-MM-DD.

## [Unreleased]

### Added
- **Smart lights follow the agenda** (`lights:` in `config.yaml`, off by default): the service tells a webhook (e.g. Home
  Assistant) what lights should do: `pre` (an event starts in the next `minutes_before`, default 5), `ativo` (an event is
  happening) and `apagado`, with the **calendar color** of the event (`#RRGGBB`). Same filtering as the screen (ignore
  rules, "Busy", blocks); all-day events are skipped. Sent from a background thread, only when the state changes
  (`ativo` is repeated every `repeat_seconds`), with retries after a failure. See `config.example.yaml` and `gcal/lights.py`.
- **Status panel** (`status_panel`, off by default; configurable on the settings page): reads `status.json` from
  [pi-status-collector](https://github.com/rigonatti/pi-status-collector) and shows it as a **strip** under the calendar
  (one dot per section) or as **pages that alternate with the calendar** (Pi, VPS, Backup, Services), pinning the failing
  page while something is red. Stale data (more than 3 minutes) shows "No data" in red. See the README, "Status panel".

## [1.2.1] - 2026-12-03 — "Taller status bar"

### Changed
- The **status bar is a little taller and easier to read**: 22 px high (was 16) with 12 px text (was 10). The content
  below it gets 6 px less height; the portrait "calendar first" layout was rebalanced so the event list still fits.
  The bar can still be switched on and off on the settings page (`layout.status_bar`).

## [1.2.0] - 2026-12-03 — "Status bar on by default"

### Changed
- The **status bar is now on by default** (`layout.status_bar: true`): IP address, connection (Ethernet / Wi-Fi) with its
  status, and free disk space. Set `layout.status_bar: false` (or untick it on the settings page) to hide it.

### Upgrading from 1.1.x
- If your `config.yaml` / `settings.json` never set `layout.status_bar`, the bar appears after the update and the content
  is laid out in 16 px less height. Nothing else changes.

## [1.1.0] - 2026-12-02 — "Heartbeat, status bar, light mode and Google Calendar API"

### Added
- **Google Calendar source through the API** (`type: google`, OAuth, read-only): real event titles for calendars whose iCal
  feed only exposes "Busy", and every calendar of an account (`calendars: all`). One-time browser authorization with
  `python -m gcal.auth`; the Pi only needs the token file. Standard library only. Declined and cancelled events are skipped.
- Settings page: Google accounts show as rows (rename, color, **Test**); the page keeps them intact when saving.
- **Clock with seconds** next to the minutes, following the Pi's clock. It is updated every second as a tiny screen
  region (~10-14 KB instead of a ~300 KB full frame), so it also works as a **heartbeat**: if the seconds stop, the Pi,
  the service or the screen link has hung.
- **Status bar** (optional, `layout.status_bar`): a thin bar at the top with the Pi's IP address, the connection in use
  (Ethernet / Wi-Fi, with signal bars and network name when there is room) and its status (online / no internet /
  offline), plus the free disk space. Adapts to every orientation.
- **Light / dark appearance** (`layout.appearance`): the whole screen, the status bar and the alert screens are recolored.
- Settings page: **Show the status bar** checkbox and **Appearance** selector, both with live preview.

### Changed
- Calendars are downloaded in a background thread and the system status is read in another, so a slow network can no
  longer freeze the clock.
- The full frame is only re-sent when something visible changes (the clock is no longer part of it).
- Updated screenshots in the README (now showing the seconds).

### Notes
- Calendars saved from the settings page live in `settings.json`, which **overrides** the `calendars` list of `config.yaml`:
  edit the entry there (or on the page) when switching a calendar to `type: google` on a Pi that already uses the page.
- With the Google consent screen in *Testing* (External) mode, Google expires the token after 7 days; use an *Internal*
  consent screen (Workspace) or publish the app to avoid re-authorizing.
- With the status bar on, the content is laid out in the remaining height (16 px less).
- Wi-Fi network names need `iwgetid` (wireless-tools) or `nmcli` (NetworkManager); everything else works without them.

## [1.0.0] - 2026-12-01 — Initial release
- Next appointments + monthly calendar for the Turing Smart Screen 3.5" (rev. A) on a Raspberry Pi.
- Multi-account ICS sources (Google Calendar, iCloud, ...) with recurrences, time zones, de-duplication, ignore rules and offline cache.
- Flash alerts before events and an optional second flash at event time.
- Two event-list themes (default, "Rigonatti Theme"), event styles (side bar / colored background), weekly strip view,
  agenda-only layout, four orientations, English / Portuguese screen.
- Settings web page with live preview (English / Portuguese), hot reload, systemd services.
- Licensed under GPL-3.0-or-later.
