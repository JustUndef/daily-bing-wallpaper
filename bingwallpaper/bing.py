# -*- coding: utf-8 -*-
"""Bing HPImageArchive API and the download core: candidate URLs, filenames,
dedupe and atomic writes. No configuration, no UI."""
import logging
import os
import tempfile
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

BING_BASE = "https://www.bing.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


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
    # urlbase e.g. /th?id=OHR.Waterfall_DE-de12345
    ub = img.get("urlbase") or ""
    # take the part after 'OHR.' up to the next '_' or the end
    if "OHR." in ub:
        slug = ub.split("OHR.", 1)[1]
    else:
        slug = ub.rsplit("/", 1)[-1]
    # cut at the first '_'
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
