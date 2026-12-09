"""Where things live: per-user data folder, Pictures folder, install folder."""
import ctypes
import os
import sys
from pathlib import Path
from typing import List

# Folder name under %APPDATA%. Kept from v1 so existing settings are found.
APP_DATA_NAME = "BingWallpaperDownloader"

# Repository root when running from source; the onefile extraction folder
# when running as a Nuitka build.
PACKAGE_PARENT = Path(__file__).resolve().parent.parent


def app_data_dir() -> Path:
    """%APPDATA%\\BingWallpaperDownloader (config, state, logs)"""
    root = os.getenv("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(root) / APP_DATA_NAME


def app_dirs() -> List[Path]:
    """Directories the app may be installed in (Nuitka onefile: argv[0] is the real exe)"""
    dirs = []
    if sys.argv and sys.argv[0]:
        dirs.append(Path(sys.argv[0]).resolve().parent)
    dirs.append(PACKAGE_PARENT)
    return list(dict.fromkeys(dirs))


def get_pictures_folder() -> Path:
    """The user's real Pictures folder (may be redirected, e.g. to OneDrive)"""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                        ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]
        # FOLDERID_Pictures {33E28130-4E1E-4676-835A-98395C3BC3BB}
        folder_id = GUID(0x33E28130, 0x4E1E, 0x4676,
                         (ctypes.c_ubyte * 8)(0x83, 0x5A, 0x98, 0x39, 0x5C, 0x3B, 0xC3, 0xBB))
        path_ptr = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None,
                                                       ctypes.byref(path_ptr)) == 0:
            try:
                return Path(path_ptr.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(path_ptr)
    except Exception:
        pass
    return Path.home() / "Pictures"


def resolve_download_folder(value) -> Path:
    """Empty -> per-user default; environment variables are expanded"""
    if value:
        return Path(os.path.expandvars(str(value)))
    return get_pictures_folder() / "BingWallpapers"
