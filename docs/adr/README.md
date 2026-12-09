# Architecture Decision Records

Why the app is built the way it is. Format and rules: [0001](0001-record-architecture-decisions.md),
template: [0000](0000-template.md).

| # | Decision | Status |
|---|----------|--------|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-python-compiled-with-nuitka-onefile.md) | Python, compiled to onefile executables with Nuitka | Accepted |
| [0003](0003-inno-setup-installer.md) | Inno Setup installer | Accepted, narrowed by 0010 |
| [0004](0004-json-config-in-appdata.md) | JSON config file in %APPDATA% | Accepted, amended by 0010, 0013 |
| [0005](0005-per-user-scheduled-task.md) | Per-user install mode and per-user scheduled task | Accepted; superseded by 0008, 0009 when v2 ships |
| [0006](0006-date-prefixed-filenames.md) | Date-prefixed filenames and skip-by-default dedupe | Accepted |
| [0007](0007-pause-on-manual-selection.md) | Pause automatic wallpaper changes after a manual selection | Accepted |
| [0008](0008-tray-app-is-the-runtime.md) | The tray app is the runtime; it schedules downloads itself | Proposed |
| [0009](0009-autostart-via-hkcu-run.md) | Autostart via HKCU Run value, toggled in the app | Proposed |
| [0010](0010-settings-owned-by-the-app.md) | Settings are owned by the app; the installer only installs | Proposed |
| [0011](0011-single-executable.md) | One executable with command-line modes | Proposed |
| [0012](0012-settings-dialog-tkinter-subprocess.md) | Settings dialog in tkinter, run as a separate process | Proposed |
| [0013](0013-separate-settings-and-state.md) | Separate settings from runtime state | Proposed |
| [0014](0014-default-market-from-windows-locale.md) | Default market from the Windows locale | Proposed |

When v2 ships: set 0008-0014 to *Accepted* and 0005 to *Superseded*.
