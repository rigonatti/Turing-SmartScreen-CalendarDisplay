# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Thiago Rigonatti <https://www.rigonatti.com> (https://github.com/rigonatti)
# This file is part of Gcal, licensed under the GNU GPL v3 or later; see the LICENSE file at the repository root.
"""Display adapters: RealDisplay (turing-smart-screen-python library) and FileDisplay (PNG, no hardware)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

from .render import LAYOUT_OF


class FileDisplay:
    """--dry-run mode: writes the last frame to a PNG."""

    def __init__(self, orientation: str, out: str = "out/dry_run.png", **_):
        self.orientation, self.out = orientation, Path(out)
        self.out.parent.mkdir(parents=True, exist_ok=True)

    def set_orientation(self, orientation: str) -> None:
        self.orientation = orientation

    def show(self, img: Image.Image) -> None:
        self._frame = img.copy()
        img.save(self.out)

    def show_region(self, img: Image.Image, x: int, y: int) -> None:
        """Update a small part of the last frame (the seconds clock), like the real screen does."""
        if getattr(self, "_frame", None) is None:
            return
        self._frame.paste(img, (x, y))
        self._frame.save(self.out)

    def close(self) -> None:
        pass


class RealDisplay:
    """Turing 3.5" rev. A through LcdCommRevA. The library is only imported (GPL-3.0), never copied into this repo."""

    def __init__(self, orientation: str, com_port: str = "AUTO", brightness: int = 25,
                 lib_path: str = "~/turing-smart-screen-python", reset_on_start: bool = False, **_):
        lib = os.path.expanduser(lib_path)
        if not Path(lib, "library").is_dir():
            raise FileNotFoundError(f"turing-smart-screen-python library not found at {lib} (see display.lib_path)")
        sys.path.insert(0, lib)
        from library.lcd.lcd_comm import Orientation          # noqa: E402
        from library.lcd.lcd_comm_rev_a import LcdCommRevA     # noqa: E402

        # width/height are always portrait; rotation is done only through SetOrientation (library rule)
        self.lcd = LcdCommRevA(com_port=com_port, display_width=320, display_height=480)
        if reset_on_start:
            self.lcd.Reset()
        self.lcd.InitializeComm()
        # the official monitor sends ScreenOff when it stops: without ScreenOn the screen stays dark
        self.lcd.ScreenOn()
        self.lcd.SetBrightness(brightness)
        self._Orientation = Orientation
        self.set_orientation(orientation)

    def set_orientation(self, orientation: str) -> None:
        self.lcd.SetOrientation(getattr(self._Orientation, orientation.upper()))
        self.layout = LAYOUT_OF[orientation]

    def show(self, img: Image.Image) -> None:
        self.lcd.DisplayPILImage(img, 0, 0)

    def show_region(self, img: Image.Image, x: int, y: int) -> None:
        """Send only a small rectangle (a few KB instead of ~300 KB): fast enough to update every second."""
        self.lcd.DisplayPILImage(img, x, y)

    def close(self) -> None:
        self.lcd.closeSerial()
