# -*- coding: utf-8 -*-
"""Entry point of BingWallpaperTray.exe (system tray app).

The code lives in the bingwallpaper package; this file only exists so the v1
build and installer keep working until v2 ships a single executable.
"""
from bingwallpaper.tray import main

if __name__ == "__main__":
    main()
