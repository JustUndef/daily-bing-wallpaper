# Bing Wallpaper Downloader

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![GitHub release](https://img.shields.io/github/v/release/JustUndef/daily-bing-wallpaper)](https://github.com/JustUndef/daily-bing-wallpaper/releases)
[![GitHub stars](https://img.shields.io/github/stars/JustUndef/daily-bing-wallpaper)](https://github.com/JustUndef/daily-bing-wallpaper/stargazers)

A lightweight **open-source alternative to the Microsoft Bing Wallpaper app** for Windows 10 and 11. It downloads the daily Bing image of the day in up to 4K and sets it as your desktop background — no ads, no browser extension, no changes to your search settings, and no administrator rights required.

**[📥 Download Latest Release](https://github.com/JustUndef/daily-bing-wallpaper/releases/latest)**

![System tray menu of Bing Wallpaper Downloader](docs/tray_menu.png)

## Features

- Downloads high-resolution Bing wallpapers (up to 4K UHD / 3840x2160)
- Automatically sets the latest wallpaper as desktop background
- System tray app to browse previous wallpapers (previous / next / jump to latest)
- Keeps a local archive of all wallpapers in a folder of your choice
- Supports multiple markets (regions) with fallback options
- Can download multiple days of wallpapers (up to 8 days back)
- Smart file management with skip/unique/overwrite modes
- Runs daily and at login via Windows Task Scheduler (per user, no admin rights)
- Install for the current user only or for all users

## For End Users - Using the Installer

### Download and Install

1. Download `BingWallpaperDownloader_Setup.exe` from the releases
2. Double-click the installer
3. Choose the install mode:
   - **Install for me only** (recommended): no administrator rights needed, installs to `%LOCALAPPDATA%\Programs`
   - **Install for all users**: requires administrator rights, installs to `Program Files`. Every user gets their own settings and scheduled task the first time they start the tray app.
4. Follow the setup wizard:
   - **Choose Install Location**: Select where to install the program
   - **Download Folder**: Choose where wallpapers will be saved (default: Pictures\BingWallpapers)
   - **Market Selection**: Pick your region (affects available images)
   - **Resolution**: Choose your preferred quality (4K recommended)
   - **Download Settings**: 
      - Number of wallpapers to download (1-8)
      - Whether to automatically set as desktop background
   - **Startup Options**:
      - Run daily and at login (downloads wallpaper automatically)
      - Start system tray app at login (for manual control and navigation)

### What Gets Installed

- The executables in `%LOCALAPPDATA%\Programs` (only for me) or `Program Files` (all users)
- `default_config.json` next to the executables with the settings chosen in the installer (template for each user's config)
- A per-user Windows Task Scheduler entry `BingWallpaperDownloader_<username>` (if autostart enabled; runs without admin rights)
- Configuration stored in `%APPDATA%\BingWallpaperDownloader\config.json` (logs in the `logs` subfolder)
- Download folder automatically created

### Updating

Running a newer installer updates the existing installation in place and keeps your settings and wallpapers. The installer reuses the install mode you chose before ("for me only" or "for all users") and does not ask again.

**Switching the install mode** (e.g. from "for all users" to "for me only"): uninstall the existing version first, then run the new installer.

**Upgrading from version 1.1.2 or older:** these versions always installed for all users (administrator rights). Updating works as described above. If you want to switch to "for me only", uninstall the old version first, and answer **No** to both questions (delete configuration / delete wallpapers) to keep your data. Note: in these old versions, answering "Yes" to the wallpaper question deletes the *entire* download folder, including any other files in it.

### Uninstalling

1. Go to Windows Settings > Apps > Apps & features
2. Find "Bing Wallpaper Downloader"
3. Click Uninstall
4. You'll be asked whether to delete your configuration and the downloaded wallpapers (only files created by this app are deleted; the folder is removed only if it is empty afterwards)

## For Developers - Building from Source

Design docs: [VISION.md](VISION.md), [AGENTS.md](AGENTS.md) (also for AI coding agents), [decision records](docs/adr/README.md), [v2 plan](docs/plans/v2.md).

### Prerequisites

1. **Python 3.10+** - [Download](https://www.python.org/downloads/)
2. **Inno Setup 6.0+** - [Download](https://jrsoftware.org/isdl.php)
3. **Visual Studio Build Tools** (for Nuitka) - [Download](https://visualstudio.microsoft.com/downloads/)
   - Install "Desktop development with C++"

### Development Setup (VS Code)

If you want to develop and get IntelliSense working:

```powershell
# 1. Create virtual environment
python -m venv .venv

# 2. Activate it
.\.venv\Scripts\Activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install dev dependencies (for testing)
pip install pytest

# 5. Reload VS Code window (Ctrl+Shift+P -> "Reload Window")
```

After this, VS Code should recognize all imports and provide IntelliSense.

### Build Steps

#### Option 1: Build Everything (EXE + Installer)

```powershell
.\bing_wallpaper.build.ps1
```

This will:
- Create a virtual environment
- Install dependencies (nuitka, requests)
- Compile Python to standalone EXE
- Build the installer with Inno Setup

Output files:
- `dist/BingWallpaperDownloader.exe` - Standalone executable
- `installer_output/BingWallpaperDownloader_Setup.exe` - Full installer

#### Option 2: Build Only the EXE

```powershell
.\bing_wallpaper.build.ps1 -BuildInstaller:$false
```

#### Option 3: Build with Code Signing

```powershell
# Using certificate from Windows certificate store
.\bing_wallpaper.build.ps1 -Sign:$true -CertSource store

# Using PFX file
.\bing_wallpaper.build.ps1 -Sign:$true -CertSource pfx -PfxPath "path\to\cert.pfx" -PfxPassword "password"
```

### Build Script Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `-Console` | `$false` | Show console window |
| `-Sign` | `$false` | Enable code signing |
| `-BuildInstaller` | `$true` | Build Inno Setup installer |
| `-InnoSetupPath` | `C:\Program Files (x86)\Inno Setup 6\ISCC.exe` | Path to Inno Setup compiler |
| `-IconIco` | `""` | Custom icon for EXE |
| `-LTO` | `$true` | Link-time optimization |

### Running Tests

The project includes comprehensive unit tests using pytest:

```powershell
# Install test dependencies
pip install pytest

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_bing.py -v
```

**Test Coverage:**
- Configuration file loading and validation
- Filename sanitization and slug extraction
- Date parsing from image metadata
- URL candidate generation
- File extension detection
- Tray app configuration management
- Wallpaper list scanning
- Task scheduler integration

Tests live in `tests/` and cover core functionality and edge cases.

### Manual Usage (Without Installer)

Run the standalone EXE with command-line arguments:

```powershell
# Download today's wallpaper and set as background
.\BingWallpaperDownloader.exe --set-latest

# Download 8 days of wallpapers from German Bing
.\BingWallpaperDownloader.exe --mkt de-DE --count 8

# Custom download location
.\BingWallpaperDownloader.exe --out "D:\Wallpapers" --set-latest

# Specify resolution preferences
.\BingWallpaperDownloader.exe --res "3840x2160,2560x1440,1920x1080"
```

### Command-Line Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--mkt` | `de-DE` | Primary market (de-DE, en-US, en-GB, fr-FR, etc.) |
| `--fallback-mkts` | `en-US` | Fallback markets (comma-separated) |
| `--count` | `8` | Number of wallpapers to download (1-8) |
| `--out` | `%USERPROFILE%\Pictures\BingWallpapers` | Download directory |
| `--res` | `UHD,3840x2160,2560x1440,1920x1200,1920x1080` | Resolution preferences |
| `--mode` | `skip` | File handling: `skip`, `unique`, or `overwrite` |
| `--name-mode` | `slug` | Filename format: `slug` or `title` |
| `--set-latest` | (off) | Set latest wallpaper as desktop background |

### File Handling Modes

- **skip**: Don't re-download existing files (efficient)
- **unique**: Append _1, _2, etc. if file exists
- **overwrite**: Replace existing files

### Filename Modes

- **slug**: Use Bing's OHR identifier (e.g., `2025-01-16_Waterfall.jpg`) - More reliable
- **title**: Use image title from metadata - More descriptive but may have duplicates

## Project Structure

```
daily-bing-wallpaper/
├── bingwallpaper/              # Application code (download core, config, tray app, CLI)
├── bing_wallpaper.py           # Entry script of the downloader EXE
├── bing_wallpaper_tray.py      # Entry script of the tray EXE
├── tests/                      # pytest suites
├── bing_wallpaper.build.ps1    # Build script (creates EXEs and installer)
├── installer.iss               # Inno Setup script (GUI installer)
├── docs/                       # Decision records, plans, screenshots
├── dist/                       # Compiled EXE output
├── installer_output/           # Installer output
└── build/                      # Build artifacts and venv
```

## How It Works

1. Queries Bing's `HPImageArchive.aspx` API for wallpaper metadata
2. Builds candidate URLs with different resolutions and formats
3. Downloads the highest available resolution (tries UHD → 4K → 2K → Full HD)
4. Saves with date + identifier filename (e.g., `2025-01-16_Waterfall.jpg`)
5. Optionally sets as Windows desktop wallpaper via Win32 API

## Autostart Configuration

The installer offers two independent startup options:

### Automatic Wallpaper Download
- Uses Windows Task Scheduler
- Runs daily at 9 AM + 1 minute after user login
- Automatically downloads and sets wallpaper
- Requires user to be logged in (for wallpaper setting)
- Won't start if already running

### System Tray Manager
- Starts at user login
- Provides manual control over downloads
- Navigate through wallpaper history
- Enable/disable automatic downloads
- See current wallpaper info

**You can enable both, either one, or neither** - they work independently.

## Troubleshooting

### Installer Issues

**"Inno Setup not found"**
- Download and install Inno Setup 6: https://jrsoftware.org/isdl.php

**"MSVC not found"**
- Install Visual Studio Build Tools with C++ workload

### Runtime Issues

**"Download failed"**
- Check internet connection
- Try different market with `--mkt en-US`
- Some regions may have temporary API issues

**"Wallpaper not setting"**
- Requires Windows (uses Windows API)
- May need to run as administrator on some systems
- Check that `--set-latest` flag is used

**Scheduled task not running**
- Open Task Scheduler (`taskschd.msc`)
- Look for "BingWallpaperDownloader"
- Check "Last Run Result" for errors
- Ensure "Run whether user is logged on or not" is NOT set (requires password)

## License

MIT License - Feel free to use, modify, and distribute.

## Credits

- Bing for providing beautiful daily wallpapers
- Nuitka for Python-to-binary compilation
- Inno Setup for professional installers
