# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""System status for the status bar: IP address, connection (Ethernet / Wi-Fi) and its state, free disk space.

Linux-first (Raspberry Pi): reads /proc and /sys, uses `iwgetid`/`nmcli` for the Wi-Fi name when available.
On other systems it degrades gracefully (fewer fields). Nothing here needs root."""
from __future__ import annotations

import shutil
import socket
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class NetStatus:
    ip: str | None = None
    kind: str | None = None          # "ethernet" | "wifi" | None (unknown)
    iface: str | None = None
    link_up: bool = False            # the interface has a link/carrier and an address
    internet: bool | None = None     # True/False after a reachability check, None = not checked yet
    ssid: str | None = None          # Wi-Fi network name
    bars: int | None = None          # Wi-Fi signal, 0-4
    disk_free_gb: int = 0
    disk_total_gb: int = 0
    disk_free_pct: int = 0


# ---- parsers (pure functions, unit-tested) ----

def parse_default_iface(route_text: str) -> str | None:
    """Interface of the default route (lowest metric) from the text of /proc/net/route."""
    best: tuple[int, str] | None = None
    for line in route_text.splitlines()[1:]:
        f = line.split()
        if len(f) < 8 or f[1] != "00000000":
            continue
        try:
            flags, metric = int(f[3], 16), int(f[6])
        except ValueError:
            continue
        if flags & 0x2 and (best is None or metric < best[0]):
            best = (metric, f[0])
    return best[1] if best else None


def parse_wireless_bars(wireless_text: str, iface: str) -> int | None:
    """Wi-Fi signal as 0-4 bars from the link quality (0-70) in /proc/net/wireless."""
    for line in wireless_text.splitlines():
        if line.strip().startswith(iface + ":"):
            f = line.split(":", 1)[1].split()
            try:
                link = float(f[1].rstrip("."))
            except (IndexError, ValueError):
                return None
            return max(0, min(4, round(link / 70 * 4)))
    return None


def iface_kind(iface: str | None) -> str | None:
    if not iface:
        return None
    if iface.startswith("wl") or Path("/sys/class/net", iface, "wireless").exists():
        return "wifi"
    return "ethernet"


# ---- collectors ----

def _read(path: str) -> str:
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def _first_up_iface() -> str | None:
    base = Path("/sys/class/net")
    if not base.is_dir():
        return None
    for p in sorted(base.iterdir()):
        if p.name != "lo" and _read(str(p / "operstate")).strip() == "up":
            return p.name
    return None


def _iface_ip(iface: str | None) -> str | None:
    if iface:
        try:                                         # Linux: SIOCGIFADDR
            import fcntl
            import struct
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                packed = fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", iface[:15].encode()))
            return socket.inet_ntoa(packed[20:24])
        except Exception:
            pass
    try:                                             # fallback: the address used for the default route (sends nothing)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def _ssid() -> str | None:
    for cmd in (["iwgetid", "-r"], ["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"]):
        if not shutil.which(cmd[0]):
            continue
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=1.5).stdout
        except (OSError, subprocess.TimeoutExpired):
            continue
        if cmd[0] == "nmcli":
            out = "\n".join(l.split(":", 1)[1] for l in out.splitlines() if l.startswith("yes:"))
        out = out.strip().splitlines()
        if out and out[0].strip():
            return out[0].strip()
    return None


def internet_ok(timeout: float = 1.5) -> bool:
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def collect(check_internet: bool = True, disk_path: str = "/") -> NetStatus:
    iface = parse_default_iface(_read("/proc/net/route")) or _first_up_iface()
    kind = iface_kind(iface)
    ip = _iface_ip(iface)
    link_up = bool(ip) and (not iface or _read(f"/sys/class/net/{iface}/operstate").strip() in ("up", "unknown", ""))
    ssid = bars = None
    if kind == "wifi":
        bars = parse_wireless_bars(_read("/proc/net/wireless"), iface or "")
        ssid = _ssid()
    internet = internet_ok() if (check_internet and link_up) else (False if not link_up else None)
    try:
        du = shutil.disk_usage(disk_path)
        gb = 1024 ** 3
        free, total = round(du.free / gb), round(du.total / gb)
        pct = round(du.free / du.total * 100) if du.total else 0
    except OSError:
        free = total = pct = 0
    return NetStatus(ip, kind, iface, link_up, internet, ssid, bars, free, total, pct)


class StatusMonitor:
    """Refreshes the status in a background thread (the internet check can take a second or two),
    so the main loop - and the seconds on the clock - never block on it."""

    def __init__(self, interval: float = 15.0, disk_path: str = "/"):
        self.interval, self.disk_path = interval, disk_path
        self._status = collect(check_internet=False, disk_path=disk_path)   # quick first value, no network wait
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="gcal-status", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._status = collect(True, self.disk_path)
            except Exception:                                  # never kill the thread
                pass
            self._stop.wait(self.interval)

    def get(self) -> NetStatus:
        return self._status

    def stop(self) -> None:
        self._stop.set()
