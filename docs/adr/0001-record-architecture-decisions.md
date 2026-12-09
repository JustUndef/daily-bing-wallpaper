# 0001. Record architecture decisions

- **Status:** Accepted
- **Date:** 2026-12-09

## Context

The project grew from a single script into a downloader, a tray app and an
installer that interact through a config file, a scheduled task and startup
shortcuts. The reasons behind those choices lived only in commit messages and
memory, which made it hard to tell which parts were deliberate and which were
accidents of history. AI agents working on the code have the same problem.

## Decision

Record significant decisions as short Markdown ADRs in `docs/adr/`, numbered
sequentially, using `0000-template.md`. Decisions made before this ADR are
recorded retroactively (ADRs 0002-0007) and marked as such.

An ADR is never rewritten after it is accepted except for its status line. A
changed decision gets a new ADR that supersedes the old one.

## Consequences

- New contributors and agents can find *why* before changing *what*.
- Small overhead per significant change. Bug fixes and refactors that don't
  change a decision need no ADR.
