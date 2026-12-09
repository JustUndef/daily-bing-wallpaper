# 0012. Settings dialog in tkinter, run as a separate process

- **Status:** Proposed (v2)
- **Date:** 2026-12-09

## Context

The app needs a small settings window. pystray on Windows runs its own Win32
message loop; tkinter requires its own loop on the thread that created it, and
is not thread-safe. Mixing both in one process is a known source of hangs.

## Decision

- Build the dialog with tkinter/ttk (stdlib, no new dependency).
- The tray app opens it by starting `DailyBingWallpaper.exe --settings` as a child
  process; at most one dialog at a time (named mutex, like the tray's
  single-instance check).
- The dialog writes `config.json` atomically and manages the Run value
  (ADR 0009) itself, then exits.
- The tray app notices changes by checking `config.json`'s mtime on its
  existing periodic refresh and when the dialog process exits, and reloads.

## Consequences

- No threading between two GUI toolkits; a crash in the dialog cannot take down
  the tray.
- Slight startup delay when opening settings (onefile extraction, ~1 s).
- Nuitka needs `--enable-plugin=tk-inter`, which adds Tcl/Tk to the exe
  (several MB). Measure; if unacceptable, reconsider (see alternatives).
- Settings must stay valid when edited by hand or by an older version: the
  loader validates and falls back per key, never fails as a whole.

## Alternatives considered

- tkinter in-process with pystray `run_detached()`: possible, but fragile and
  hard to test.
- Native Win32 dialog via ctypes: no extra size, but a lot of code for a folder
  picker, combo boxes and validation.
- A web view or Qt: far too heavy for seven settings.
