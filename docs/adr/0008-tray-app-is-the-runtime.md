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
3. runs a download when `last_success_date` (see 0013) is not today, or when
   the previous attempt failed and its retry backoff (15 min, 30 min, 1 h, then
   hourly) has passed,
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
  icon can still schedule `BingWallpaper.exe --download` themselves (ADR 0011);
  the app no longer manages that.
- "Today" is the local date. Bing's image changes at different times per market;
  the 30-minute check plus "nothing new" being cheap (skip mode, ADR 0006)
  makes the exact change time irrelevant. If the API still returns yesterday's
  image, the run counts as success only when today's `startdate` was seen;
  otherwise it retries on the backoff schedule.
- v2 must delete the v1 scheduled task on first run (migration, see plan).

## Alternatives considered

- Keep the scheduled task, drop the tray autostart: no navigation UI, and the
  task still needs all the `schtasks` code.
- Keep both, but make the tray disable the task while it runs: more
  coordination code, not less.
- A Windows service: needs admin, runs in session 0 and cannot set the
  user's wallpaper.
