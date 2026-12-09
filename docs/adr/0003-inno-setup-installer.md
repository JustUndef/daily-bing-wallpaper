# 0003. Inno Setup installer

- **Status:** Accepted (recorded retroactively). The scope of what the
  installer does is narrowed by [0010](0010-settings-owned-by-the-app.md).
- **Date:** 2026-01-16

## Context

Users expect a normal Windows installer with Start-menu entries, an entry in
"Apps & features" and a clean uninstall.

## Decision

Use Inno Setup 6 (`installer.iss`). It supports per-user and per-machine
installs (`PrivilegesRequiredOverridesAllowed=dialog`), upgrades in place via a
fixed `AppId`, and is free and scriptable in CI.

## Consequences

- Custom logic is written in Inno's Pascal Script, which is awkward (no JSON
  library, ANSI string pitfalls). Keep that logic minimal.
- `AppId` must never change, or upgrades become side-by-side installs.

## Alternatives considered

Not recorded at the time; reconstructed reasoning:


- MSI/WiX: heavier, harder to maintain for a one-person project.
- MSIX/Store: sandboxing complicates setting wallpapers and writing to the
  user's Pictures folder; Store distribution not wanted.
