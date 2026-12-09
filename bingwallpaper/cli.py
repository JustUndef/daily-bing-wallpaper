# -*- coding: utf-8 -*-
"""One-shot download from the command line (v1: BingWallpaperDownloader.exe).

Defaults come from the user's config.json; every one can be overridden by an
argument.
"""
import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional

from . import bing, config, desktop, paths
from .log import setup_logger

logger = logging.getLogger(__name__)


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
    cfg = config.load_config()
    logger.info(f"Config loaded from: {config.CONFIG_FILE}")

    file_mode = cfg.get("file_mode", "skip")
    if file_mode not in ("skip", "unique", "overwrite"):
        logger.warning(f"Invalid file_mode in config: {file_mode!r} - using 'skip'")
        file_mode = "skip"
    name_mode = cfg.get("name_mode", "slug")
    if name_mode not in ("slug", "title"):
        logger.warning(f"Invalid name_mode in config: {name_mode!r} - using 'slug'")
        name_mode = "slug"

    # Set defaults from config file, can be overridden by CLI args
    p = argparse.ArgumentParser(description="Downloads the Bing images of the last days (HPImageArchive)")
    p.add_argument("--mkt", default=str(cfg.get("market", "de-DE")),
                   help="Primary market, e.g. de-DE or en-US.")
    p.add_argument("--fallback-mkts", default=str(cfg.get("fallback_markets", "en-US")),
                   help="Comma-separated markets to try if the primary one returns nothing.")
    p.add_argument("--count", type=int, default=_to_int(cfg.get("image_count", 8), 8),
                   help="Number of images, 1-8 (today and the days before).")
    p.add_argument("--out", default=str(paths.resolve_download_folder(cfg.get("download_folder"))),
                   help="Download folder.")
    p.add_argument("--res", default=str(cfg.get("resolution", "UHD,3840x2160,2560x1440,1920x1200,1920x1080")),
                   help="Comma-separated resolutions in order of preference.")
    p.add_argument("--mode", choices=["skip", "unique", "overwrite"], default=file_mode,
                   help="skip: don't download images that already exist; "
                        "unique: append _1, _2 if a file with the same name exists; "
                        "overwrite: replace an existing file with the same name.")
    p.add_argument("--name-mode", choices=["slug", "title"], default=name_mode,
                   help="File name from the OHR slug (robust) or from the title.")
    p.add_argument("--set-latest", action=argparse.BooleanOptionalAction,
                   default=_to_bool(cfg.get("set_latest", False)),
                   help="Set the newest image as desktop wallpaper.")
    args = p.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Download directory: {out_dir}")
    preferred_res = [x.strip() for x in args.res.split(",") if x.strip()]
    markets = [args.mkt.strip()] + [m.strip() for m in args.fallback_mkts.split(",") if m.strip()]
    markets = list(dict.fromkeys(m for m in markets if m))  # dedupe, keep order
    logger.info(f"Markets: {markets}, Resolutions: {preferred_res}")

    user_paused = _to_bool(cfg.get("user_paused", False))
    count = min(8, max(1, args.count))

    logger.info(f"Fetching metadata for {count} images from markets: {markets}")
    _, imgs = bing.fetch_metadata(markets, count)
    if not imgs:
        logger.warning("Failed to fetch any image metadata")
        print("No images could be downloaded.", file=sys.stderr)
        return 1

    new_files: List[Path] = []
    existing_files: List[Path] = []
    failed = 0
    latest_path: Optional[Path] = None

    # idx is the position in Bing's archive (0 = today), used for the date fallback
    for idx, img in enumerate(imgs):
        if args.mode == "skip":
            existing = bing.find_existing(out_dir, img, args.name_mode, idx)
            if existing:
                # Already have it - don't download several MB again for nothing
                logger.info(f"Skipping existing file: {existing.name}")
                existing_files.append(existing)
                if latest_path is None:
                    latest_path = existing
                continue

        try:
            data, ct = bing.download_first(bing.build_candidate_urls(img, preferred_res))
        except Exception as e:
            failed += 1
            logger.warning(f"Failed to download image {idx}: {e}")
            continue

        target = out_dir / bing.build_filename(img, ct, name_mode=args.name_mode, img_idx=idx)
        if args.mode == "unique":
            target = bing.next_unique_path(target)

        try:
            bing.write_atomic(target, data)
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
        print("No images could be downloaded.", file=sys.stderr)
        return 1

    logger.info(f"{len(new_files)} new image(s), {len(existing_files)} already present, {failed} failed")
    if new_files:
        print("Saved:")
        for pth in new_files:
            print(f"- {pth.name}")
    else:
        print("Nothing new downloaded - all images already present.")

    if args.set_latest and latest_path:
        if user_paused:
            logger.info("Not setting wallpaper - auto-update paused by user (tray app)")
        else:
            try:
                desktop.set_wallpaper(latest_path)
                logger.info(f"Wallpaper set to: {latest_path.name}")
                print(f"Wallpaper set: {latest_path}")
            except Exception as e:
                logger.error(f"Failed to set wallpaper: {e}", exc_info=True)
                print(f"Setting the wallpaper failed: {e}", file=sys.stderr)
                return 1

    logger.info("=== Bing Wallpaper Downloader Completed ===")
    return 0


def run(argv: Optional[List[str]] = None) -> int:
    """Entry point of the downloader executable: logging + error handling around main()"""
    setup_logger("downloader")
    try:
        return main(argv)
    except SystemExit:
        raise
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"Error: {e}", file=sys.stderr)
        return 1
