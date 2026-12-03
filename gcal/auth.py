# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""One-time Google authorization: python -m gcal.auth [--config config.yaml] [--calendar NAME] [--client FILE]

Run it on a computer with a browser (your Mac), then copy the token file to the Pi. Read-only access to Google Calendar."""
import argparse
import sys
from pathlib import Path

from .google import GoogleError, _slug, authorize
from .sources import load_config


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--calendar", help="name of the `type: google` calendar in the config (optional if there is only one)")
    ap.add_argument("--client", help="OAuth client JSON from Google Cloud (default: google.client_file or google-client.json)")
    ap.add_argument("--no-browser", action="store_true", help="only print the address instead of opening a browser")
    a = ap.parse_args()
    cfg = load_config(a.config)
    base = Path(cfg["_dir"])
    entries = [c for c in cfg["calendars"] if c.get("type") == "google"]
    if a.calendar:
        entries = [c for c in entries if c["name"] == a.calendar]
    if len(entries) != 1:
        names = [c["name"] for c in cfg["calendars"] if c.get("type") == "google"]
        print("Add a calendar with `type: google` to the config first (see README), "
              "and pass --calendar NAME if there are several." + (f" Found: {names}" if names else ""), file=sys.stderr)
        return 2
    entry = entries[0]
    client = Path(a.client or base / (cfg.get("google") or {}).get("client_file", "google-client.json"))
    token = base / entry.get("token_file", f"google-token-{_slug(entry['name'])}.json")
    if not client.exists():
        print(f"OAuth client file not found: {client}\nDownload it from Google Cloud Console (Credentials > OAuth client ID > "
              f"Desktop app) and save it there.", file=sys.stderr)
        return 2
    try:
        path = authorize(client, token, opener=(lambda url: None) if a.no_browser else __import__("webbrowser").open)
    except GoogleError as exc:
        print(f"Authorization failed: {exc}", file=sys.stderr)
        return 1
    print(f"\nAuthorized. Token saved to {path} (mode 600).")
    print(f"Copy it next to the config.yaml on the Pi, for example:\n  scp {path} pi@<pi>:~/Turing-SmartScreen-CalendarDisplay/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
