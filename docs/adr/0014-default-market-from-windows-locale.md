# 0014. Default market from the Windows locale

- **Status:** Proposed (v2)
- **Date:** 2026-12-09

## Context

v1 defaults to the `de-DE` market (the author's region) unless the installer
page is changed. With the installer pages gone (ADR 0010), the default matters
more: most new users will never open the market setting.

## Decision

For a **new** configuration only, the default market is the user's Windows
locale (`GetUserDefaultLocaleName`, e.g. `de-DE`, `en-GB`) if Bing offers that
market, otherwise `en-US`. `fallback_markets` stays `en-US`. Existing configs
keep their market; migration never changes it.

The list of supported markets lives in one place in the code and is also what
the settings dialog offers.

## Consequences

- Sensible region-specific images and descriptions without any setup.
- A locale Bing does not support (e.g. `de-AT`) falls back to `en-US`, not to a
  "close" market. Mapping such locales (`de-AT` → `de-DE`) can be added later
  if users ask.
- Tests must mock the locale call.
