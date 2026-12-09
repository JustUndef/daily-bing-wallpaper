"""Read and set the Windows desktop wallpaper."""
import ctypes
from pathlib import Path
from typing import Optional

SPI_GETDESKWALLPAPER = 0x0073
SPI_SETDESKWALLPAPER = 20
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDWININICHANGE = 0x02


def get_wallpaper() -> Optional[Path]:
    """The currently set wallpaper, or None"""
    buf = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, len(buf), buf, 0)
    return Path(buf.value) if buf.value else None


def set_wallpaper(path: Path) -> None:
    """Set the wallpaper; raises OSError on failure"""
    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(path.resolve()), SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE
    )
    if ok == 0:
        raise ctypes.WinError()
