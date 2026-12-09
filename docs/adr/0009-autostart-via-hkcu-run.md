# 0009. Autostart via HKCU Run value, toggled in the app

- **Status:** Proposed (v2). Supersedes the autostart part of
  [0005](0005-per-user-scheduled-task.md).
- **Date:** 2026-12-09

## Context

v1 creates a Startup-folder shortcut at install time (per user or, for
all-users installs, in the common Startup folder). It can only be changed by
re-running the installer or deleting the shortcut by hand, and a common Startup
shortcut cannot be removed by a normal user.

## Decision

"Start with Windows" is a per-user setting in the app. Enabling it writes the
value `DailyBingWallpaper` = `"<install dir>\DailyBingWallpaper.exe"` to
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`; disabling deletes it. The
registry is the source of truth: the settings dialog reads the value instead of
a copy in `config.json`. If the value exists but points to another path (app
moved or reinstalled elsewhere), the app rewrites it on start.

The installer creates no Startup shortcut. On first run the app enables
autostart by default (checkbox pre-ticked in the first-run settings dialog).

## Consequences

- Per user, no admin, changeable any time, visible in Task Manager's
  "Startup apps" where Windows lets users disable it. (Windows stores that
  disable flag under `...\Explorer\StartupApproved\Run`; the app should read it
  and show autostart as off when the user disabled it there.)
- In all-users installs, each user must start the app once from the Start menu
  to get autostart. Acceptable: they also need to confirm their settings.
- On uninstall, the installer removes the value for the uninstalling user.
  Other users' values point to a missing exe; Windows ignores those silently.

## Alternatives considered

- Startup-folder shortcut created by the app: equivalent, but a file in the
  user's Start menu tree is easier to break and harder to detect reliably.
- HKLM Run for all-users installs: needs admin to change, the problem this
  ADR is solving.
