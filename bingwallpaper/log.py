"""
Logging setup for the executables.

Modules log via logging.getLogger(__name__); all of them are children of the
"bingwallpaper" package logger, which setup_logger() connects to a daily log
file per process ("downloader", "tray").
"""
import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta

from . import paths

PACKAGE_LOGGER = "bingwallpaper"


def setup_logger(name: str, log_dir: Path = None, max_age_days: int = 7) -> logging.Logger:
    """
    Set up a logger with file and console handlers
    
    Args:
        name: Log file prefix (e.g., 'downloader', 'tray')
        log_dir: Directory for log files (default: %APPDATA%/BingWallpaperDownloader/logs)
        max_age_days: Delete logs older than this many days
    
    Returns:
        The configured package logger
    """
    # Determine log directory
    if log_dir is None:
        # Same base directory as the config file (%APPDATA%)
        log_dir = paths.app_data_dir() / "logs"
    
    # Create log directory if it doesn't exist
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Clean up old log files
    cleanup_old_logs(log_dir, max_age_days)
    
    # Create logger
    logger = logging.getLogger(PACKAGE_LOGGER)
    logger.setLevel(logging.INFO)
    
    # Prevent duplicate handlers if logger already exists
    if logger.handlers:
        return logger
    
    # File handler - daily log file
    log_file = log_dir / f"{name}_{datetime.now().strftime('%Y%m%d')}.log"
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    
    # Console handler (only if console is available - in the windowed
    # Nuitka builds sys.stdout is None)
    console_handler = None
    if sys.stdout is not None:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.WARNING)
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    if console_handler is not None:
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    return logger


def cleanup_old_logs(log_dir: Path, max_age_days: int):
    """Delete log files older than max_age_days"""
    try:
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        
        for log_file in log_dir.glob("*.log"):
            try:
                # Get file modification time
                file_time = datetime.fromtimestamp(log_file.stat().st_mtime)
                
                if file_time < cutoff_date:
                    log_file.unlink()
            except Exception:
                # Ignore errors when deleting individual files
                pass
    except Exception:
        # Ignore errors during cleanup
        pass
