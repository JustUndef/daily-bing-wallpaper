# -*- coding: utf-8 -*-
"""The v1 entry scripts (built into the two executables) must keep importing."""


def test_downloader_entry_point():
    import bing_wallpaper
    from bingwallpaper import cli
    assert bing_wallpaper.run is cli.run


def test_tray_entry_point():
    import bing_wallpaper_tray
    from bingwallpaper import tray
    assert bing_wallpaper_tray.main is tray.main
