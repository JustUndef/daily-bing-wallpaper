# 0008. The tray app is the runtime; it schedules downloads itself

- **Status:** Proposed (v2). Supersedes [0005](0005-per-user-scheduled-task.md).
- **Date:** 2026-12-09

## Context

v1 has two ways to get daily wallpapers: a scheduled task that runs the
downloader, and a tray app that can start at login. With the tray in autostart
the task is redundant, yet the installer offers every combination, and the tray
app spends ~200 lines managing the task through `schtasks`. Users cannot tell
which mechanism is doing what.

## Decision

The tray app is the only thing that runs in the background. It owns a
scheduler thread that:

1. checks shortly after start (about 30 s, to let the network come up),
2. then checks every 30 minutes,
3. runs a download when the next Bing image is due, or when the previous
   attempt failed and its retry backoff (15 min, 30 min, 1 h, then hourly) has
   passed. "Due" is `fullstartdate` of the newest image seen (UTC,
   `YYYYMMDDHHMM`, stored in `state.json`, see 0013) plus 24 hours. Without a
   stored value (first run, v1 state) a download is due immediately,
4. notices sleep/resume implicitly: a check that is overdue after wake-up runs
   immediately (compare wall-clock time to the planned time instead of relying
   on the sleep duration).

The download runs in-process (the core module is imported, not spawned), on a
worker thread, one at a time. "Download now" uses the same path.

"Auto-download" becomes a setting (`auto_download`, default true) that turns
the scheduler on or off. No scheduled task is created anymore.

## Consequences

- One mental model: if the tray app runs, wallpapers update.
- Deletes task XML generation, `schtasks` querying/parsing, the legacy task
  fallback and the localized-output workarounds.
- Downloads only happen while the tray app runs. Users who don't want a tray
  icon can still schedule `DailyBingWallpaper.exe --download` themselves (ADR 0011);
  the app no longer manages that.
- Bing's image changes at a different time per market, and `startdate` is a
  UTC date: for `de-DE` the image of 9 December starts at 23:00 UTC on
  8 December and has `startdate` 20261208 (checked 2026-12-09). Comparing
  `startdate` with the local date would therefore retry all day for European
  markets. `fullstartdate` + 24 h gives the exact change time instead. If the
  API returns no newer image at that time, the run counts as a failure and
  retries on the backoff schedule.
- The file name keeps using `startdate` (ADR 0006), so for some markets the
  date in the name is the UTC day before. That is v1 behaviour and stays, to
  keep sorting and dedupe of existing archives intact.
- v2 must delete the v1 scheduled task on first run (migration, see plan).

## Alternatives considered

- Keep the scheduled task, drop the tray autostart: no navigation UI, and the
  task still needs all the `schtasks` code.
- Keep both, but make the tray disable the task while it runs: more
  coordination code, not less.
- A Windows service: needs admin, runs in session 0 and cannot set the
  user's wallpaper.
