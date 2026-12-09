# 0006. Date-prefixed filenames and skip-by-default dedupe

- **Status:** Accepted (recorded retroactively)
- **Date:** 2026-01-16

## Context

Bing's API returns up to 8 days of images. Runs overlap, markets return the
same image under different titles, and the content type (and therefore the
extension) is only known after downloading.

## Decision

- Filenames are `YYYY-MM-DD_<identifier>.<ext>`, where the date is Bing's
  `startdate` and the identifier is the `OHR.` slug (default `name_mode=slug`)
  or the sanitized title (`name_mode=title`).
- Default `file_mode=skip`: before downloading, look for an existing file with
  the same stem and *any* known image extension; if found and non-empty, skip.
- Images are written atomically (temp file + `os.replace`).

## Consequences

- The tray app sorts by the date prefix, not mtime (a batch writes today's
  image first, so mtime order is wrong).
- The uninstaller can delete only files matching `????-??-??_*.<ext>` and never
  touches other files in the folder. Changing the naming scheme breaks both
  sorting and safe deletion; treat it as a compatibility surface.
