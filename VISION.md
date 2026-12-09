# Vision

## Purpose

Give Windows users Bing's daily image as their desktop wallpaper without the
baggage of the official Bing Wallpaper app: no ads, no browser extension, no
changes to search settings, no administrator rights, no account.

## Who it is for

- People who like the daily Bing image and want it on their desktop, set and
  forget.
- People who want to keep a local archive of the images and occasionally flip
  back to an older one.
- Power users who want to script the download themselves.

## What "good" looks like

1. **Install, tick one box, forget it.** After installation the wallpaper
   changes every day with no further interaction.
2. **One mental model.** There is one app. If it is running, wallpapers update.
   Every setting can be changed in that app at any time; nothing is locked in at
   install time.
3. **Quiet.** A tray icon, no windows popping up, no notifications unless asked
   for, negligible CPU and memory.
4. **Respectful of the user's machine.** Per-user, no admin, no background
   services, no telemetry. Uninstalling leaves nothing behind except what the
   user chose to keep.
5. **Robust.** Works on localized Windows, with redirected Pictures folders,
   after sleep, with flaky networks, and across upgrades without losing settings
   or wallpapers.

## Principles

- **The app owns its configuration.** The installer copies files; the app
  decides and changes everything else.
- **Prefer the simplest mechanism Windows offers** (a `HKCU\...\Run` value over
  a scheduled task, a timer over a service).
- **The download core stays usable on its own** from the command line.
- **Never destroy user data** that the app did not create.
- **Small and boring code.** Fewer moving parts beat clever ones; delete code
  that only exists to coordinate other code.

## Non-goals

- Other image sources (Unsplash, NASA, Spotlight, ...). Maybe later, not now.
- macOS or Linux.
- Lock screen images, multi-monitor per-screen wallpapers, slideshows.
- Image editing, overlays, or showing the image description on the desktop.
- Auto-update of the app itself (releases come from GitHub).

## Legal

Images are copyrighted by Microsoft and their respective owners and are
licensed for personal desktop wallpaper use. The app is unofficial and not
affiliated with Microsoft or Bing; it must never imply otherwise (no Bing logos
or trademarks in the UI or icons).
