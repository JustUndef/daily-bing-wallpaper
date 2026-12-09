"""User configuration: %APPDATA%\\BingWallpaperDownloader\\config.json

The single definition of the default settings. Functions read CONFIG_FILE at
call time, so tests can monkeypatch it.
"""
import json
import logging
import os
from typing import Optional, Tuple

from . import paths

logger = logging.getLogger(__name__)

CONFIG_FILE = paths.app_data_dir() / "config.json"
# Written by the v1 installer next to the executables; template for each user's config.json
DEFAULT_CONFIG_NAME = "default_config.json"

DEFAULTS = {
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


def load_installer_defaults() -> dict:
    """Settings chosen in the installer (default_config.json in the app folder)"""
    for base in paths.app_dirs():
        f = base / DEFAULT_CONFIG_NAME
        if f.exists():
            try:
                with open(f, "r", encoding="utf-8-sig") as fh:
                    data = json.load(fh)
                if isinstance(data, dict):
                    return data
            except Exception as e:
                logger.warning(f"Could not read {f}: {e}")
    return {}


def read_user_config() -> Optional[dict]:
    """The user's config.json, or None if missing/unreadable"""
    if not CONFIG_FILE.exists():
        return None
    try:
        # utf-8-sig tolerates a BOM (e.g. config written by the installer)
        with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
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
    tmp = CONFIG_FILE.with_name(CONFIG_FILE.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    os.replace(tmp, CONFIG_FILE)


def new_user_config() -> dict:
    """Config for a user who has none yet: built-in defaults + installer choices"""
    config = dict(DEFAULTS)
    config.update(load_installer_defaults())
    return config


def load_or_create() -> Tuple[dict, bool]:
    """Load the user's config; create it from the defaults if there is none.

    Returns (config, created). An existing but unreadable file is never
    overwritten: the result is then ({}, False) and the callers fall back to
    their built-in defaults.
    """
    config = read_user_config()
    if config is not None:
        logger.info(f"Loaded config from {CONFIG_FILE}")
        return config, False
    if CONFIG_FILE.exists():
        return {}, False
    # First start for this user (e.g. "all users" install, other account)
    config = new_user_config()
    try:
        write_user_config(config)
        logger.info(f"Created config file from defaults: {CONFIG_FILE}")
    except Exception as e:
        logger.warning(f"Could not create config file: {e}")
    return config, True


def load_config() -> dict:
    """The user's config (created from the defaults if missing, {} if unreadable)"""
    return load_or_create()[0]
