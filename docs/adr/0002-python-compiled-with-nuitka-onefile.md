# 0002. Python, compiled to onefile executables with Nuitka

- **Status:** Accepted (recorded retroactively)
- **Date:** 2026-01-16

## Context

The project started as a Python script run by a scheduled task. End users
should not need a Python installation.

## Decision

Keep the code in Python and ship standalone executables built with Nuitka in
`--onefile` mode (MSVC, LTO, windowed). The build is defined in
`bing_wallpaper.build.ps1` and mirrored in the GitHub workflows.

## Consequences

- No runtime dependency for users; one exe per entry point.
- Onefile extracts to a temp dir at start: `sys.executable` is in that temp
  dir, the real install folder is `Path(sys.argv[0]).parent`. Data files (icons)
  must be bundled with `--include-data-files`.
- Each exe bundles its own copy of Python (~10-20 MB each). This is one reason
  for ADR 0011 (single executable).
- Builds need MSVC build tools; CI uses `Nuitka/Nuitka-Action`.

## Alternatives considered

- PyInstaller: the reason for preferring Nuitka was not recorded at the time.
- Rewrite in C#/.NET: native UI and smaller binaries, but throws away working,
  tested code. Revisit only if Python becomes the bottleneck.
