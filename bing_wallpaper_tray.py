# -*- coding: utf-8 -*-
"""
Bing Wallpaper Downloader - System Tray Manager
Manages wallpaper auto-download, enables/disables scheduled task, and allows navigation through downloaded wallpapers.
"""

import ctypes
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from xml.sax.saxutils import escape as xml_escape
from datetime import datetime
from pathlib import Path
from typing import List, Optional

try:
    import pystray
    from pystray import MenuItem as item
    from PIL import Image, ImageDraw
except ImportError:
    print("Error: Required packages not installed.")
    print("Please install: pip install pystray pillow")
    sys.exit(1)

# Import logging
from logger import setup_logger

# Configuration storage
CONFIG_FILE = Path(os.getenv('APPDATA', '')) / 'BingWallpaperDownloader' / 'config.json'
# Written by the installer next to the executables; template for each user's config.json
DEFAULT_CONFIG_NAME = 'default_config.json'
# Machine-wide task name used by version 1.1.2 and older (created by the elevated installer)
LEGACY_TASK_NAME = "BingWallpaperDownloader"
DOWNLOADER_EXE = "BingWallpaperDownloader.exe"
REFRESH_INTERVAL_SECONDS = 60

# Downloader file names start with the Bing date: "2025-01-17_Slug.jpg"
_DATE_PREFIX = re.compile(r'^(\d{4}-\d{2}-\d{2})_')

BUILTIN_DEFAULTS = {
    "download_folder": "",  # empty = <Pictures of the current user>\BingWallpapers
    "market": "de-DE",
    "fallback_markets": "en-US",
    "resolution": "UHD,3840x2160,2560x1440,1920x1200,1920x1080",
    "image_count": 8,
    "set_latest": False,
    "file_mode": "skip",
    "name_mode": "slug",
    "autostart": False,
    "user_paused": False,
}

# Initialize logger
logger = setup_logger('tray')


def user_task_name() -> str:
    """Scheduled task names are machine-wide, so each user gets their own task"""
    user = re.sub(r'[\\/:*?"<>|]', '_', os.environ.get('USERNAME', '') or 'user')
    return f"{LEGACY_TASK_NAME}_{user}"


def _app_dirs() -> List[Path]:
    """Directories the app may be installed in (Nuitka onefile: argv[0] is the real exe)"""
    dirs = []
    if sys.argv and sys.argv[0]:
        dirs.append(Path(sys.argv[0]).resolve().parent)
    dirs.append(Path(__file__).resolve().parent)
    return list(dict.fromkeys(dirs))


def load_installer_defaults() -> dict:
    """Settings chosen in the installer (default_config.json in the app folder)"""
    for base in _app_dirs():
        f = base / DEFAULT_CONFIG_NAME
        if f.exists():
            try:
                with open(f, 'r', encoding='utf-8-sig') as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    return data
            except Exception as e:
                logger.warning(f"Could not read {f}: {e}")
    return {}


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


def read_user_config() -> Optional[dict]:
    """The user's config.json, or None if missing/unreadable"""
    if not CONFIG_FILE.exists():
        return None
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8-sig') as f:
            config = json.load(f)
        if not isinstance(config, dict):
            raise ValueError("config root is not a JSON object")
        return config
    except Exception as e:
        logger.warning(f"Could not load config file: {e}")
        return None


def write_user_config(config: dict) -> None:
    """Atomic write: never leave a half-written config behind"""
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_name(CONFIG_FILE.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def new_user_config() -> dict:
    """Config for a user who has none yet: built-in defaults + installer choices"""
    config = dict(BUILTIN_DEFAULTS)
    config.update(load_installer_defaults())
    return config

def check_single_instance() -> bool:
    """
    Check if another instance of the tray app is already running.
    Returns True if this is the only instance, False if another is running.
    Uses a Windows mutex to prevent multiple instances.
    """
    try:
        # Use Windows API to create a named mutex
        # CreateMutexW(lpMutexAttributes, bInitialOwner, lpName)
        # use_last_error=True: ctypes.windll's GetLastError() can be clobbered by
        # ctypes itself between calls, so read it via ctypes.get_last_error().
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        ERROR_ALREADY_EXISTS = 183

        # "Local\" = per user session. "Global\" would block the tray app for
        # every other user logged in on the same machine (fast user switching).
        mutex_name = "Local\\BingWallpaperTrayMutex"
        logger.info(f"Attempting to create mutex: {mutex_name}")
        mutex = kernel32.CreateMutexW(None, False, mutex_name)

        if mutex:
            last_error = ctypes.get_last_error()
            logger.info(f"Mutex handle: {mutex}, GetLastError: {last_error}")
            if last_error == ERROR_ALREADY_EXISTS:
                # Another instance is already running
                logger.info("Another instance detected - closing mutex and exiting")
                kernel32.CloseHandle(mutex)
                return False
            else:
                # We created the mutex, store handle globally so it persists
                logger.info("First instance - holding mutex")
                globals()['_mutex_handle'] = mutex
                return True
        else:
            # Failed to create mutex
            logger.warning("Failed to create mutex for single instance check")
            return True
    except Exception as e:
        logger.warning(f"Could not check single instance: {e}")
        # If check fails, allow the instance to run
        return True


class WallpaperManager:
    def __init__(self):
        self.first_run = False
        self.config = self.load_config()
        self.wallpaper_dir = resolve_download_folder(self.config.get('download_folder'))
        self.current_wallpaper_index = 0
        self.wallpapers: List[Path] = []
        self.task_name = self.resolve_task_name()
        self.auto_enabled = self.is_task_enabled()
        self.user_paused = self.config.get('user_paused', False)
        self.refresh_wallpaper_list()

    def load_config(self) -> dict:
        """Load the user's config; create it from the installer defaults on first run"""
        config = read_user_config()
        if config is not None:
            logger.info(f"Loaded config from {CONFIG_FILE}")
            return config
        if CONFIG_FILE.exists():
            return {}  # unreadable - don't overwrite the user's file
        # First start for this user (e.g. "all users" install, other account)
        config = new_user_config()
        self.first_run = True
        try:
            write_user_config(config)
            logger.info(f"Created config file from defaults: {CONFIG_FILE}")
        except Exception as e:
            logger.warning(f"Could not create config file: {e}")
        return config

    def resolve_task_name(self) -> str:
        """Per-user task; fall back to the legacy machine-wide task of <= 1.1.2"""
        own = user_task_name()
        if self.task_exists(own):
            return own
        if self.task_exists(LEGACY_TASK_NAME):
            return LEGACY_TASK_NAME
        return own

    def save_config(self) -> bool:
        """Save tray-specific settings to the config file, preserving all other keys"""
        try:
            # Re-read the current file (it may have been changed meanwhile)
            config = read_user_config()
            if config is None:
                config = dict(self.config)

            # Update with tray-specific settings
            config['user_paused'] = self.user_paused
            config['last_manual_selection'] = datetime.now().isoformat()
            write_user_config(config)
            self.config = config
            return True
        except Exception as e:
            logger.error(f"Could not save config: {e}", exc_info=True)
            return False

    @staticmethod
    def _sort_key(path: Path):
        """Sort key: Bing date from the 'YYYY-MM-DD_' file name prefix, then mtime.

        Sorting by mtime alone is wrong: the downloader writes today's image
        first and older ones afterwards, so within one batch the OLDEST image
        has the newest mtime and would be treated as "latest".
        """
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        m = _DATE_PREFIX.match(path.name)
        date_key = m.group(1) if m else datetime.fromtimestamp(mtime).strftime('%Y-%m-%d')
        return (date_key, mtime)

    @staticmethod
    def _same_path(a: Path, b: Path) -> bool:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))

    def refresh_wallpaper_list(self):
        """Scan wallpaper directory and build sorted list (newest first)"""
        if not self.wallpaper_dir.exists():
            self.wallpapers = []
            self.current_wallpaper_index = 0
            return

        # Find all image files (a set: glob is case-insensitive on Windows,
        # so '*.jpg' and '*.jpeg' patterns must not produce duplicates)
        images = set()
        for ext in ['*.jpg', '*.jpeg', '*.png', '*.webp', '*.bmp']:
            images.update(p for p in self.wallpaper_dir.glob(ext) if p.is_file())

        self.wallpapers = sorted(images, key=self._sort_key, reverse=True)

        # Find current wallpaper (case-insensitive path comparison)
        current = self.get_current_wallpaper()
        if current:
            for i, wp in enumerate(self.wallpapers):
                if self._same_path(wp, current):
                    self.current_wallpaper_index = i
                    return

        # Current wallpaper not in our folder - keep the index in range
        if self.current_wallpaper_index >= len(self.wallpapers):
            self.current_wallpaper_index = max(0, len(self.wallpapers) - 1)

    def get_current_wallpaper(self) -> Optional[Path]:
        """Get the currently set Windows wallpaper"""
        SPI_GETDESKWALLPAPER = 0x0073
        buf = ctypes.create_unicode_buffer(512)
        ctypes.windll.user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, len(buf), buf, 0)
        path_str = buf.value
        if path_str:
            return Path(path_str)
        return None
    
    def set_wallpaper(self, path: Path) -> bool:
        """Set Windows desktop wallpaper"""
        SPI_SETDESKWALLPAPER = 20
        SPIF_UPDATEINIFILE = 0x01
        SPIF_SENDWININICHANGE = 0x02
        try:
            result = ctypes.windll.user32.SystemParametersInfoW(
                SPI_SETDESKWALLPAPER, 0, str(path.resolve()), 
                SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE
            )
            if result != 0:
                logger.info(f"Wallpaper changed to: {path.name}")
                return True
            else:
                logger.error(f"Failed to set wallpaper: {path}")
                return False
        except Exception as e:
            logger.error(f"Error setting wallpaper: {e}", exc_info=True)
            return False
    
    def next_wallpaper(self):
        """Switch to next (newer) wallpaper"""
        if not self.wallpapers:
            return False
        
        # Can't go forward if already at newest (index 0)
        if self.current_wallpaper_index == 0:
            return False
        
        self.current_wallpaper_index = self.current_wallpaper_index - 1
        wallpaper = self.wallpapers[self.current_wallpaper_index]
        
        # If user goes back to the latest, they might want auto-update
        if self.current_wallpaper_index == 0 and self.user_paused:
            # User is back at the latest - they can manually resume if they want
            pass
        
        return self.set_wallpaper(wallpaper)
    
    def previous_wallpaper(self):
        """Switch to previous (older) wallpaper"""
        if not self.wallpapers:
            return False
        
        # Can't go back if already at oldest
        if self.current_wallpaper_index >= len(self.wallpapers) - 1:
            return False
        
        self.current_wallpaper_index = self.current_wallpaper_index + 1
        wallpaper = self.wallpapers[self.current_wallpaper_index]
        
        # If user selects an older wallpaper, pause auto-update
        if self.current_wallpaper_index > 0:
            self.user_paused = True
            self.save_config()
        
        return self.set_wallpaper(wallpaper)
    
    def jump_to_latest(self):
        """Jump directly to the latest (newest) wallpaper"""
        if not self.wallpapers:
            return False
        
        # Already at latest
        if self.current_wallpaper_index == 0:
            return False
        
        self.current_wallpaper_index = 0
        wallpaper = self.wallpapers[0]
        
        # If user jumps back to latest, they likely want auto-update to resume
        # But we'll let them manually resume if they want
        
        return self.set_wallpaper(wallpaper)
    
    def get_current_wallpaper_info(self) -> str:
        """Get info about current wallpaper"""
        if not self.wallpapers:
            return "No wallpapers found"
        
        if self.current_wallpaper_index >= len(self.wallpapers):
            return "Unknown wallpaper"
        
        wallpaper = self.wallpapers[self.current_wallpaper_index]
        index_display = self.current_wallpaper_index + 1
        total = len(self.wallpapers)
        
        # No "\n": Windows menu items drop line breaks ("name.jpg(1 of 3)")
        return f"{wallpaper.name}  ({index_display} of {total})"
    
    def is_task_enabled(self) -> bool:
        """Check if scheduled task is enabled"""
        try:
            # Query the task definition as XML: the text output of
            # "schtasks /FO LIST" is localized ("Status: Bereit" on German
            # Windows), so matching "Ready" reported the task as disabled.
            result = subprocess.run(
                ['schtasks', '/Query', '/TN', self.task_name, '/XML'],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode != 0:
                return False
            raw = result.stdout
            # schtasks declares UTF-16 but usually emits the ANSI code page
            if raw.startswith(b'\xff\xfe') or raw.startswith(b'\xfe\xff'):
                xml = raw.decode('utf-16', errors='replace')
            else:
                xml = raw.decode('mbcs' if os.name == 'nt' else 'utf-8', errors='replace')
            settings = re.search(r'<Settings>(.*?)</Settings>', xml, re.S)
            if not settings:
                return True  # task exists, no settings block -> enabled by default
            # A disabled task has <Enabled>false</Enabled> in <Settings>;
            # when enabled the element is usually omitted (default: true)
            enabled = re.search(r'<Enabled>\s*(true|false)\s*</Enabled>', settings.group(1), re.I)
            return not (enabled and enabled.group(1).lower() == 'false')
        except Exception as e:
            logger.error(f"Error checking task status: {e}", exc_info=True)
            return False
    
    def task_exists(self, task_name: Optional[str] = None) -> bool:
        """Check whether the scheduled task is registered at all"""
        task_name = task_name or self.task_name
        try:
            result = subprocess.run(
                ['schtasks', '/Query', '/TN', task_name],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            return result.returncode == 0
        except Exception as e:
            logger.error(f"Error querying task: {e}", exc_info=True)
            return False

    @staticmethod
    def build_task_xml(cmd: List[str], user_id: str) -> str:
        """Task definition equivalent to the installer's (daily 09:00 + at logon),
        but registered for the current user only and without elevation, so the
        tray app can create it without admin rights."""
        esc = xml_escape
        command = esc(cmd[0])
        arguments = esc(subprocess.list2cmdline(cmd[1:])) if len(cmd) > 1 else ''
        working_dir = esc(str(Path(cmd[-1] if len(cmd) > 1 else cmd[0]).parent))
        start = datetime.now().strftime('%Y-%m-%dT09:00:00')
        user = esc(user_id)
        return (
            '<?xml version="1.0" encoding="UTF-16"?>\n'
            '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\n'
            '  <RegistrationInfo>\n'
            '    <Description>Downloads daily Bing wallpaper</Description>\n'
            '  </RegistrationInfo>\n'
            '  <Triggers>\n'
            '    <CalendarTrigger>\n'
            f'      <StartBoundary>{start}</StartBoundary>\n'
            '      <Enabled>true</Enabled>\n'
            '      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>\n'
            '    </CalendarTrigger>\n'
            '    <LogonTrigger>\n'
            '      <Enabled>true</Enabled>\n'
            f'      <UserId>{user}</UserId>\n'
            '      <Delay>PT1M</Delay>\n'
            '    </LogonTrigger>\n'
            '  </Triggers>\n'
            '  <Principals>\n'
            '    <Principal id="Author">\n'
            f'      <UserId>{user}</UserId>\n'
            '      <LogonType>InteractiveToken</LogonType>\n'
            '      <RunLevel>LeastPrivilege</RunLevel>\n'
            '    </Principal>\n'
            '  </Principals>\n'
            '  <Settings>\n'
            '    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\n'
            '    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n'
            '    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n'
            '    <StartWhenAvailable>true</StartWhenAvailable>\n'
            '    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>\n'
            '    <AllowStartOnDemand>true</AllowStartOnDemand>\n'
            '    <Enabled>true</Enabled>\n'
            '    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>\n'
            '    <Priority>7</Priority>\n'
            '  </Settings>\n'
            '  <Actions Context="Author">\n'
            '    <Exec>\n'
            f'      <Command>{command}</Command>\n'
            + (f'      <Arguments>{arguments}</Arguments>\n' if arguments else '')
            + f'      <WorkingDirectory>{working_dir}</WorkingDirectory>\n'
            '    </Exec>\n'
            '  </Actions>\n'
            '</Task>\n'
        )

    def create_task(self, task_name: Optional[str] = None) -> bool:
        """Register the scheduled task for the current user (no admin needed).

        Needed when the installer's "Run daily and at login" option was not
        selected: otherwise "Enable Auto-Download" could never work.
        """
        task_name = task_name or user_task_name()
        cmd = self._downloader_command()
        if not cmd:
            logger.error("Cannot create task: downloader executable not found")
            return False
        domain = os.environ.get('USERDOMAIN', '')
        username = os.environ.get('USERNAME', '')
        user_id = f"{domain}\\{username}" if domain else username
        xml_file = None
        try:
            fd, xml_file = tempfile.mkstemp(suffix='.xml', prefix='bingwp_task_')
            with os.fdopen(fd, 'w', encoding='utf-16') as f:
                f.write(self.build_task_xml(cmd, user_id))
            result = subprocess.run(
                ['schtasks', '/Create', '/TN', task_name, '/XML', xml_file, '/F'],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode != 0:
                err = result.stderr.decode('mbcs' if os.name == 'nt' else 'utf-8', errors='replace').strip()
                logger.error(f"Failed to create task: {err}")
                return False
            logger.info(f"Created scheduled task '{task_name}' for {user_id}: {cmd}")
            self.task_name = task_name
            return True
        except Exception as e:
            logger.error(f"Error creating task: {e}", exc_info=True)
            return False
        finally:
            if xml_file:
                try:
                    os.unlink(xml_file)
                except OSError:
                    pass

    def delete_task(self, task_name: Optional[str] = None) -> bool:
        """Remove the scheduled task (returns True if it is gone afterwards)"""
        task_name = task_name or self.task_name
        if not self.task_exists(task_name):
            return True
        result = subprocess.run(
            ['schtasks', '/Delete', '/TN', task_name, '/F'],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        if result.returncode != 0:
            logger.error(f"Failed to delete task '{task_name}'")
            return False
        logger.info(f"Deleted scheduled task '{task_name}'")
        return True

    def enable_auto_download(self, resume: bool = True):
        """Enable the scheduled task (creating it if it does not exist).
        resume=True also lifts a pause caused by a manual wallpaper selection."""
        try:
            if not self.task_exists():
                logger.info("Scheduled task not found - creating it")
                ok = self.create_task()
            else:
                result = subprocess.run(
                    ['schtasks', '/Change', '/TN', self.task_name, '/ENABLE'],
                    capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
                )
                ok = result.returncode == 0
                if not ok:
                    logger.error(f"Failed to enable task: {result.stderr}")
            if ok:
                self.auto_enabled = True
                if resume:
                    self.user_paused = False
                    self.save_config()
                logger.info("Auto-download enabled")
                return True
            return False
        except Exception as e:
            logger.error(f"Error enabling task: {e}", exc_info=True)
            return False
    
    def disable_auto_download(self):
        """Disable the scheduled task"""
        try:
            result = subprocess.run(
                ['schtasks', '/Change', '/TN', self.task_name, '/DISABLE'],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode == 0:
                self.auto_enabled = False
                logger.info("Auto-download disabled")
                return True
            else:
                logger.error(f"Failed to disable task: {result.stderr}")
                return False
        except Exception as e:
            logger.error(f"Error disabling task: {e}", exc_info=True)
            return False

    def refresh_task_state(self):
        """Re-read the scheduled task state (may be changed outside the app)"""
        self.auto_enabled = self.is_task_enabled()
    
    def _downloader_command(self) -> Optional[List[str]]:
        """Command line to run the downloader directly, if it can be found"""
        # Installed: BingWallpaperDownloader.exe lives next to the tray exe.
        # (Nuitka onefile: sys.argv[0] is the real exe, sys.executable is in temp)
        candidates = []
        if sys.argv and sys.argv[0]:
            candidates.append(Path(sys.argv[0]).resolve().parent)
        candidates.append(Path(sys.executable).resolve().parent)
        for base in candidates:
            exe = base / DOWNLOADER_EXE
            if exe.exists():
                return [str(exe)]
        # Development: run the script with the current interpreter
        script = Path(__file__).resolve().parent / 'bing_wallpaper.py'
        if script.exists() and not getattr(sys, 'frozen', False) and '__compiled__' not in globals():
            return [sys.executable, str(script)]
        return None

    def run_download_now(self) -> bool:
        """Run a download and wait for it to finish (call from a worker thread)"""
        cmd = self._downloader_command()
        try:
            if cmd:
                logger.info(f"Running downloader: {cmd}")
                result = subprocess.run(
                    cmd, capture_output=True, timeout=600,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                logger.info(f"Downloader finished with exit code {result.returncode}")
                return result.returncode == 0

            # Fallback: trigger the scheduled task (returns immediately)
            logger.info("Downloader executable not found - triggering scheduled task")
            result = subprocess.run(
                ['schtasks', '/Run', '/TN', self.task_name],
                capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
            if result.returncode != 0:
                logger.error(f"Failed to run task: {result.stderr.strip()}")
                return False
            return True
        except Exception as e:
            logger.error(f"Error running download: {e}", exc_info=True)
            return False

    def open_wallpaper_folder(self):
        """Open wallpaper folder in Explorer"""
        try:
            self.wallpaper_dir.mkdir(parents=True, exist_ok=True)
            os.startfile(self.wallpaper_dir)
        except Exception as e:
            logger.error(f"Could not open wallpaper folder: {e}")


class TrayApp:
    def __init__(self):
        self.manager = WallpaperManager()
        self.icon = None
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._download_running = False
        # First start of this user after an "all users" install: the installer
        # could not register the scheduled task for them, so do it now
        if (self.manager.first_run and self.manager.config.get('autostart')
                and not self.manager.task_exists()):
            logger.info("First run with autostart enabled - registering scheduled task")
            self.manager.enable_auto_download()
        
    def create_icon_image(self) -> Image.Image:
        """Load the app icon for system tray"""
        # Try to load PNG first (better compatibility), then ICO
        icon_files = ['tray_icon.png', 'app_icon.ico']
        
        # Determine possible base paths
        possible_paths = []
        
        # 1. For Nuitka onefile: sys._MEIPASS or the temp extraction directory
        meipass = getattr(sys, '_MEIPASS', None)
        if meipass:
            possible_paths.append(Path(meipass))
        
        # 2. Check if running as frozen (compiled)
        if getattr(sys, 'frozen', False):
            # Executable directory
            possible_paths.append(Path(sys.executable).parent)
            # Temp extraction directory (Nuitka onefile)
            if hasattr(sys, 'argv') and sys.argv:
                possible_paths.append(Path(sys.argv[0]).parent)
        
        # 3. Development: script directory
        possible_paths.append(Path(__file__).parent)
        
        for base_path in possible_paths:
            for icon_file in icon_files:
                icon_path = base_path / icon_file
                
                try:
                    if icon_path.exists():
                        # Load the icon file
                        img = Image.open(icon_path)
                        
                        # Handle transparency for RGBA images
                        if img.mode == 'RGBA':
                            # Create white background
                            background = Image.new('RGB', img.size, (255, 255, 255))
                            background.paste(img, mask=img.split()[3])
                            img = background
                        elif img.mode != 'RGB':
                            img = img.convert('RGB')
                        
                        # Resize to standard tray icon size
                        if img.size != (64, 64):
                            img = img.resize((64, 64), Image.Resampling.LANCZOS)
                        
                        logger.info(f"Icon loaded from: {icon_file}")
                        return img
                except Exception as e:
                    logger.warning(f"Failed to load {icon_file}: {e}")
                    continue
        
        logger.warning("Using fallback icon - icon files not found")
        
        # Fallback: Create a simple icon if no file found or loading failed
        img = Image.new('RGB', (64, 64), color='white')
        draw = ImageDraw.Draw(img)
        
        # Draw a simple picture frame
        draw.rectangle([8, 8, 56, 56], outline='blue', width=3)
        draw.rectangle([12, 12, 52, 52], outline='lightblue', width=2)
        
        # Draw a simple mountain/landscape
        draw.polygon([(20, 42), (32, 25), (44, 42)], fill='green')
        draw.ellipse([38, 18, 48, 28], fill='yellow')
        
        return img
    
    def get_menu(self):
        """Build the system tray menu"""
        status_text = "🟢 Auto-Download: Enabled" if self.manager.auto_enabled else "🔴 Auto-Download: Disabled"
        if self.manager.user_paused:
            status_text += " (Paused - user selection)"

        # Determine if Previous/Next buttons should be enabled
        can_go_previous = self.manager.current_wallpaper_index < len(self.manager.wallpapers) - 1
        can_go_next = self.manager.current_wallpaper_index > 0
        show_jump_to_latest = self.manager.current_wallpaper_index > 0  # Show when not at latest
        download_text = '⏳ Downloading...' if self._download_running else '🔄 Download Now'

        return pystray.Menu(
            item(status_text, lambda: None, enabled=False),
            item(self.manager.get_current_wallpaper_info(), lambda: None, enabled=False),
            pystray.Menu.SEPARATOR,

            item('⬅️ Previous Wallpaper', self.on_previous, enabled=can_go_previous),
            item('➡️ Next Wallpaper', self.on_next, enabled=can_go_next),
            item('⏭️ Jump to Latest', self.on_jump_to_latest, visible=show_jump_to_latest),
            pystray.Menu.SEPARATOR,

            item(
                '✓ Enable Auto-Download' if not self.manager.auto_enabled else '✗ Disable Auto-Download',
                self.on_toggle_auto
            ),
            item('▶️ Resume Auto-Update', self.on_resume, visible=self.manager.user_paused),
            item(download_text, self.on_download_now, enabled=not self._download_running),
            pystray.Menu.SEPARATOR,

            item('📁 Open Wallpaper Folder', self.on_open_folder),
            item('🔄 Refresh List', self.on_refresh),
            pystray.Menu.SEPARATOR,

            item('❌ Exit', self.on_exit)
        )

    def on_previous(self):
        """Handle previous wallpaper"""
        with self._lock:
            # Re-sync first: a scheduled download may have added images or
            # changed the wallpaper since the menu was last built
            self.manager.refresh_wallpaper_list()
            self.manager.previous_wallpaper()
        self.update_menu()

    def on_next(self):
        """Handle next wallpaper"""
        with self._lock:
            self.manager.refresh_wallpaper_list()
            self.manager.next_wallpaper()
        self.update_menu()

    def on_jump_to_latest(self):
        """Jump to the latest (today's) wallpaper"""
        with self._lock:
            self.manager.refresh_wallpaper_list()
            self.manager.jump_to_latest()
        self.update_menu()

    def on_toggle_auto(self):
        """Toggle auto-download"""
        with self._lock:
            if self.manager.auto_enabled:
                self.manager.disable_auto_download()
            else:
                self.manager.enable_auto_download()
            # Show the real state, even if the change failed
            self.manager.refresh_task_state()
        self.update_menu()

    def on_resume(self):
        """Resume auto-update after manual selection"""
        with self._lock:
            self.manager.user_paused = False
            self.manager.save_config()
            if not self.manager.auto_enabled:
                self.manager.enable_auto_download()
            # Go back to latest wallpaper
            self.manager.refresh_wallpaper_list()
            self.manager.current_wallpaper_index = 0
            if self.manager.wallpapers:
                self.manager.set_wallpaper(self.manager.wallpapers[0])
        self.update_menu()

    def on_download_now(self):
        """Trigger immediate download in the background"""
        if self._download_running:
            return
        self._download_running = True
        self.update_menu()

        def worker():
            try:
                self.manager.run_download_now()
            finally:
                self._download_running = False
                with self._lock:
                    self.manager.refresh_wallpaper_list()
                self.update_menu()

        threading.Thread(target=worker, daemon=True).start()

    def on_open_folder(self):
        """Open wallpaper folder"""
        self.manager.open_wallpaper_folder()

    def on_refresh(self):
        """Refresh wallpaper list"""
        with self._lock:
            self.manager.refresh_wallpaper_list()
            self.manager.refresh_task_state()
        self.update_menu()

    def on_exit(self):
        """Exit application"""
        self._stop_event.set()
        if self.icon:
            self.icon.stop()

    def update_menu(self):
        """Update the tray menu"""
        if self.icon:
            self.icon.menu = self.get_menu()

    def _periodic_refresh(self):
        """Keep the menu in sync with downloads done by the scheduled task
        and wallpaper changes made outside the tray app."""
        while not self._stop_event.wait(REFRESH_INTERVAL_SECONDS):
            try:
                with self._lock:
                    before = (list(self.manager.wallpapers), self.manager.current_wallpaper_index)
                    self.manager.refresh_wallpaper_list()
                    after = (self.manager.wallpapers, self.manager.current_wallpaper_index)
                if before != after:
                    self.update_menu()
            except Exception as e:
                logger.warning(f"Periodic refresh failed: {e}")

    def run(self):
        """Start the system tray application"""
        icon_image = self.create_icon_image()
        self.icon = pystray.Icon(
            "BingWallpaperDownloader",
            icon_image,
            "Bing Wallpaper Downloader",
            menu=self.get_menu()
        )
        threading.Thread(target=self._periodic_refresh, daemon=True).start()
        self.icon.run()


def setup_user() -> int:
    """Per-user setup, called by the installer (as the non-elevated user who
    started Setup): apply the installer choices to this user's config.json and
    create or remove this user's scheduled task."""
    logger.info("=== Per-user setup (--setup-user) ===")
    try:
        installer_defaults = load_installer_defaults()
        existing = read_user_config() or {}
        # Installer choices win; keep everything else (e.g. user_paused)
        config = {**BUILTIN_DEFAULTS, **existing, **installer_defaults}
        write_user_config(config)
        logger.info(f"Wrote user config: {CONFIG_FILE}")

        manager = WallpaperManager()
        if config.get('autostart'):
            ok = manager.enable_auto_download(resume=False)
        else:
            # Autostart deselected: remove this user's task (if any)
            ok = manager.delete_task(user_task_name())
        return 0 if ok else 1
    except Exception as e:
        logger.error(f"Per-user setup failed: {e}", exc_info=True)
        return 1


def main():
    logger.info("=== Bing Wallpaper Tray App Starting ===")

    if '--setup-user' in sys.argv[1:]:
        sys.exit(setup_user())

    # Check if another instance is already running
    if not check_single_instance():
        logger.warning("Another instance is already running - exiting")
        ctypes.windll.user32.MessageBoxW(
            0,
            "Bing Wallpaper Downloader is already running.\n\nCheck your system tray for the icon.",
            "Already Running",
            0x40  # MB_ICONINFORMATION
        )
        sys.exit(0)
    
    try:
        app = TrayApp()
        logger.info("Tray app initialized successfully")
        app.run()
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
