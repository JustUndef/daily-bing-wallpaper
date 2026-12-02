# -*- coding: utf-8 -*-
import argparse
import ctypes
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple
import urllib.parse

import requests

# Import logging
from logger import setup_logger

BING_BASE = "https://www.bing.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# Config file location
CONFIG_FILE = Path(os.getenv('APPDATA', '')) / 'BingWallpaperDownloader' / 'config.json'
# Written by the installer next to the executables; template for each user's config.json
DEFAULT_CONFIG_NAME = 'default_config.json'

# Keep in sync with BUILTIN_DEFAULTS in bing_wallpaper_tray.py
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
logger = setup_logger('downloader')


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


def load_config() -> dict:
    """Load the user's config; create it from the installer defaults if missing"""
    if not CONFIG_FILE.exists():
        # First run for this user: built-in defaults + installer choices
        config = dict(BUILTIN_DEFAULTS)
        config.update(load_installer_defaults())
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
            logger.info(f"Created config file from defaults: {CONFIG_FILE}")
        except Exception as e:
            logger.warning(f"Could not create config file: {e}")
        return config

    # Config file exists - load it
    try:
        # utf-8-sig tolerates a BOM (e.g. config written by the installer)
        with open(CONFIG_FILE, 'r', encoding='utf-8-sig') as f:
            config = json.load(f)
        if not isinstance(config, dict):
            raise ValueError("config root is not a JSON object")
        logger.info(f"Loaded config from {CONFIG_FILE}")
        return config
    except Exception as e:
        logger.warning(f"Could not load config file: {e}")
        return {}

def fetch_images_json(mkt: str, idx: int, count: int) -> List[dict]:
    """Fetch multiple images at once from Bing API"""
    url = (
        f"{BING_BASE}/HPImageArchive.aspx?"
        f"format=js&idx={idx}&n={count}&mkt={urllib.parse.quote(mkt)}"
    )
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
        data = r.json()
        imgs = data.get("images") or []
        if imgs:
            logger.info(f"Fetched {len(imgs)} image(s) metadata for market={mkt}, idx={idx}, count={count}")
        else:
            logger.warning(f"No images found for market={mkt}, idx={idx}, count={count}")
        return imgs
    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to fetch images metadata: {e}")
        return []
    except Exception as e:
        logger.error(f"Unexpected error fetching metadata: {e}", exc_info=True)
        return []

def build_candidate_urls(img: dict, preferred_res: List[str]) -> List[str]:
    urls = []
    url = img.get("url")
    urlbase = img.get("urlbase")
    # Preferred resolutions first. The API's "url" field always points to the
    # 1920x1080 variant, so it must only be used as a last-resort fallback -
    # otherwise the user's resolution preference (e.g. UHD) is never honored.
    if urlbase:
        base = urllib.parse.urljoin(BING_BASE, urlbase)
        for res in preferred_res:
            for ext in [".jpg", ".png", ".webp"]:
                urls.append(f"{base}_{res}{ext}")
    if url:
        urls.append(urllib.parse.urljoin(BING_BASE, url))
    # Dedupe keep order
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out

def guess_ext_from_ct(ct: Optional[str]) -> str:
    if not ct:
        return ".jpg"
    ct = ct.lower()
    if "jpeg" in ct or "jpg" in ct: return ".jpg"
    if "png" in ct: return ".png"
    if "webp" in ct: return ".webp"
    if "bmp" in ct: return ".bmp"
    return ".jpg"

def download_first(urls: List[str]) -> Tuple[bytes, str]:
    last = None
    with requests.Session() as s:
        for u in urls:
            try:
                r = s.get(u, headers=HEADERS, timeout=30)
                r.raise_for_status()
                data = r.content
                if len(data) < 10 * 1024:
                    last = RuntimeError("Response too small")
                    logger.warning(f"Image too small from {u[:50]}...")
                    continue
                ct = r.headers.get("Content-Type", "") or "image/jpeg"
                logger.info(f"Successfully downloaded image ({len(data)} bytes)")
                return data, ct
            except Exception as e:
                logger.warning(f"Failed to download from {u[:50]}...: {e}")
                last = e
    logger.error("All download attempts failed")
    raise last or RuntimeError("Download failed")

def sanitize(name: str) -> str:
    for ch in '<>:"/\\|?*':
        name = name.replace(ch, "_")
    return name.strip()

def extract_slug(img: dict) -> str:
    # urlbase z. B. /th?id=OHR.Waterfall_DE-de12345
    ub = img.get("urlbase") or ""
    # nimm Teil nach 'OHR.' bis zum nächsten '_' oder Ende
    if "OHR." in ub:
        slug = ub.split("OHR.", 1)[1]
    else:
        slug = ub.rsplit("/", 1)[-1]
    # bis zum ersten '_' trennen
    slug = slug.split("_", 1)[0]
    return slug or "unknown"

def date_from_img(img: dict, fallback_idx: Optional[int] = None) -> str:
    raw = img.get("startdate")  # yyyyMMdd
    if raw:
        try:
            return datetime.strptime(raw, "%Y%m%d").strftime("%Y-%m-%d")
        except Exception:
            logger.warning(f"Invalid date format in startdate: {raw}")
    
    # If no valid startdate, try to use the image's index position to estimate the date
    # idx=0 is today, idx=1 is yesterday, etc.
    if fallback_idx is not None:
        estimated_date = datetime.now() - timedelta(days=fallback_idx)
        logger.warning(f"Missing startdate, estimating date based on index {fallback_idx}: {estimated_date.strftime('%Y-%m-%d')}")
        return estimated_date.strftime("%Y-%m-%d")
    
    # Last resort: return "unknown" to preserve order without incorrect dates
    logger.error("Cannot determine date for image - no startdate and no index")
    return "unknown"

def build_filename(img: dict, ct: str, name_mode: str = "slug", img_idx: Optional[int] = None) -> str:
    d = date_from_img(img, img_idx)
    slug = extract_slug(img)
    title = img.get("title") or ""
    if name_mode == "title" and title:
        base = f"{d}_{title}"
    else:
        base = f"{d}_{slug}"
    base = sanitize(base)
    if len(base) > 140:
        base = base[:140].rstrip("_")
    return base + guess_ext_from_ct(ct)

def set_wallpaper(path: Path):
    SPI_SETDESKWALLPAPER = 20
    SPIF_UPDATEINIFILE = 0x01
    SPIF_SENDWININICHANGE = 0x02
    ok = ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(path.resolve()), SPIF_UPDATEINIFILE | SPIF_SENDWININICHANGE
    )
    if ok == 0:
        raise ctypes.WinError()

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def fetch_metadata(markets: List[str], count: int) -> Tuple[str, List[dict]]:
    """Return (market, images) for the first market that delivers metadata."""
    for mkt in markets:
        imgs = fetch_images_json(mkt, 0, count)
        if imgs:
            return mkt, imgs
        logger.warning(f"No metadata from market {mkt}, trying next market")
    logger.error(f"All markets failed: {markets}")
    return "", []


def fetch_all_images(markets: List[str], count: int, preferred_res: List[str]) -> List[Tuple[bytes, str, dict]]:
    """Fetch metadata and download all images (kept for backwards compatibility)."""
    _, imgs = fetch_metadata(markets, count)
    results = []
    for img in imgs:
        try:
            data, ct = download_first(build_candidate_urls(img, preferred_res))
            results.append((data, ct, img))
        except Exception as e:
            logger.warning(f"Failed to download image: {e}")
    return results


def find_existing(out_dir: Path, img: dict, name_mode: str, img_idx: int) -> Optional[Path]:
    """Return an already downloaded file for this image (any image extension), if present.

    The final extension depends on the Content-Type of the download, so we look
    for every known image extension with the same stem.
    """
    stem = Path(build_filename(img, "image/jpeg", name_mode=name_mode, img_idx=img_idx)).stem
    for ext in IMAGE_EXTS:
        cand = out_dir / f"{stem}{ext}"
        if cand.exists() and cand.stat().st_size > 0:
            return cand
    return None


def write_atomic(target: Path, data: bytes) -> None:
    """Write via temp file + rename so an aborted run never leaves a truncated
    image behind (which 'skip' mode would otherwise keep forever)."""
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp_", suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def next_unique_path(base: Path) -> Path:
    if not base.exists():
        return base
    i = 1
    while True:
        cand = base.with_stem(f"{base.stem}_{i}")
        if not cand.exists():
            return cand
        i += 1


def _to_int(value, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _to_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def main(argv: Optional[List[str]] = None):
    logger.info("=== Bing Wallpaper Downloader Starting ===")

    # Load config file first
    config = load_config()
    logger.info(f"Config loaded from: {CONFIG_FILE}")

    file_mode = config.get("file_mode", "skip")
    if file_mode not in ("skip", "unique", "overwrite"):
        logger.warning(f"Invalid file_mode in config: {file_mode!r} - using 'skip'")
        file_mode = "skip"
    name_mode = config.get("name_mode", "slug")
    if name_mode not in ("slug", "title"):
        logger.warning(f"Invalid name_mode in config: {name_mode!r} - using 'slug'")
        name_mode = "slug"

    # Set defaults from config file, can be overridden by CLI args
    p = argparse.ArgumentParser(description="Bing week downloader (HPImageArchive) with robust dedupe")
    p.add_argument("--mkt", default=str(config.get("market", "de-DE")))
    p.add_argument("--fallback-mkts", default=str(config.get("fallback_markets", "en-US")))
    p.add_argument("--count", type=int, default=_to_int(config.get("image_count", 8), 8))
    p.add_argument("--out", default=str(resolve_download_folder(config.get("download_folder"))))
    p.add_argument("--res", default=str(config.get("resolution", "UHD,3840x2160,2560x1440,1920x1200,1920x1080")))
    p.add_argument("--mode", choices=["skip", "unique", "overwrite"], default=file_mode,
                   help="skip: existierende Bilder nicht erneut herunterladen; "
                        "unique: falls gleicher Name existiert, _1, _2 anhängen; "
                        "overwrite: bestehende Datei gleichen Namens überschreiben.")
    p.add_argument("--name-mode", choices=["slug", "title"], default=name_mode,
                   help="Dateiname aus OHR-Slug (robust) oder aus Titel.")
    p.add_argument("--set-latest", action=argparse.BooleanOptionalAction,
                   default=_to_bool(config.get("set_latest", False)))
    args = p.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Download directory: {out_dir}")
    preferred_res = [x.strip() for x in args.res.split(",") if x.strip()]
    markets = [args.mkt.strip()] + [m.strip() for m in args.fallback_mkts.split(",") if m.strip()]
    markets = list(dict.fromkeys(m for m in markets if m))  # dedupe, keep order
    logger.info(f"Markets: {markets}, Resolutions: {preferred_res}")

    user_paused = _to_bool(config.get("user_paused", False))
    count = min(8, max(1, args.count))

    logger.info(f"Fetching metadata for {count} images from markets: {markets}")
    _, imgs = fetch_metadata(markets, count)
    if not imgs:
        logger.warning("Failed to fetch any image metadata")
        print("Keine Bilder konnten heruntergeladen werden.", file=sys.stderr)
        return 1

    new_files: List[Path] = []
    existing_files: List[Path] = []
    failed = 0
    latest_path: Optional[Path] = None

    # idx is the position in Bing's archive (0 = today), used for the date fallback
    for idx, img in enumerate(imgs):
        if args.mode == "skip":
            existing = find_existing(out_dir, img, args.name_mode, idx)
            if existing:
                # Already have it - don't download several MB again for nothing
                logger.info(f"Skipping existing file: {existing.name}")
                existing_files.append(existing)
                if latest_path is None:
                    latest_path = existing
                continue

        try:
            data, ct = download_first(build_candidate_urls(img, preferred_res))
        except Exception as e:
            failed += 1
            logger.warning(f"Failed to download image {idx}: {e}")
            continue

        target = out_dir / build_filename(img, ct, name_mode=args.name_mode, img_idx=idx)
        if args.mode == "unique":
            target = next_unique_path(target)

        try:
            write_atomic(target, data)
        except OSError as e:
            failed += 1
            logger.error(f"Could not write {target}: {e}")
            continue
        logger.info(f"Saved: {target.name}")
        new_files.append(target)
        if latest_path is None:
            latest_path = target

    if not new_files and not existing_files:
        logger.warning("Failed to download any images")
        print("Keine Bilder konnten heruntergeladen werden.", file=sys.stderr)
        return 1

    logger.info(f"{len(new_files)} new image(s), {len(existing_files)} already present, {failed} failed")
    if new_files:
        print("Gespeichert:")
        for pth in new_files:
            print(f"- {pth.name}")
    else:
        print("Nichts Neues heruntergeladen - alles bereits vorhanden.")

    if args.set_latest and latest_path:
        if user_paused:
            logger.info("Not setting wallpaper - auto-update paused by user (tray app)")
        else:
            try:
                set_wallpaper(latest_path)
                logger.info(f"Wallpaper set to: {latest_path.name}")
                print(f"Wallpaper gesetzt: {latest_path}")
            except Exception as e:
                logger.error(f"Failed to set wallpaper: {e}", exc_info=True)
                print(f"Wallpaper setzen fehlgeschlagen: {e}", file=sys.stderr)
                return 1

    logger.info("=== Bing Wallpaper Downloader Completed ===")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"Fehler: {e}", file=sys.stderr)
        sys.exit(1)
