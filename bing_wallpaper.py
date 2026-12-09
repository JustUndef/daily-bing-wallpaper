# -*- coding: utf-8 -*-
"""Entry point of BingWallpaperDownloader.exe (one-shot download).

The code lives in the bingwallpaper package; this file only exists so the v1
build and installer keep working until v2 ships a single executable.
"""
import sys

from bingwallpaper.cli import run

if __name__ == "__main__":
    sys.exit(run())
