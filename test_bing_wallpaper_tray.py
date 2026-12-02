# -*- coding: utf-8 -*-
"""
Unit tests for Bing Wallpaper Tray Manager
"""
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

# Mock pystray and PIL before importing bing_wallpaper_tray
sys.modules['pystray'] = mock.MagicMock()
sys.modules['PIL'] = mock.MagicMock()
sys.modules['PIL.Image'] = mock.MagicMock()
sys.modules['PIL.ImageDraw'] = mock.MagicMock()


class TestWallpaperManagerConfig:
    """Test WallpaperManager configuration handling"""
    
    def test_load_config_no_file(self, monkeypatch):
        """Test config loading when no file exists"""
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_config = Path(tmpdir) / "nonexistent" / "config.json"
            
            # Mock the CONFIG_FILE
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', fake_config):
                from bing_wallpaper_tray import WallpaperManager
                
                # Mock other dependencies
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        # Should return default config with all required fields
                        assert "download_folder" in manager.config
                        assert "market" in manager.config
                        assert "fallback_markets" in manager.config
                        assert "resolution" in manager.config
                        assert "image_count" in manager.config
                        assert "set_latest" in manager.config
                        assert "file_mode" in manager.config
                        assert "name_mode" in manager.config
                        assert "user_paused" in manager.config
                        # Verify the config file was created
                        assert fake_config.exists()
    
    def test_load_config_valid_file(self, monkeypatch):
        """Test loading valid config file"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = Path(tmpdir) / "config"
            config_dir.mkdir()
            config_file = config_dir / "config.json"
            
            test_config = {
                "download_folder": "C:\\Test\\Wallpapers",
                "market": "en-US",
                "user_paused": True
            }
            config_file.write_text(json.dumps(test_config), encoding='utf-8')
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', config_file):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        assert manager.config["download_folder"] == "C:\\Test\\Wallpapers"
                        assert manager.config["market"] == "en-US"
                        assert manager.user_paused == True
    
    def test_save_config_preserves_existing(self):
        """Test that save_config preserves existing config values"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = Path(tmpdir) / "config"
            config_dir.mkdir()
            config_file = config_dir / "config.json"
            
            # Create initial config
            initial_config = {
                "download_folder": "C:\\Test",
                "market": "en-US"
            }
            config_file.write_text(json.dumps(initial_config), encoding='utf-8')
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', config_file):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        manager.user_paused = True
                        manager.save_config()
                
                # Read back the config
                saved_config = json.loads(config_file.read_text(encoding='utf-8'))
                assert saved_config["download_folder"] == "C:\\Test"
                assert saved_config["market"] == "en-US"
                assert saved_config["user_paused"] == True


class TestWallpaperManagerWallpaperList:
    """Test wallpaper list management"""
    
    def test_refresh_wallpaper_list_no_directory(self):
        """Test refresh when directory doesn't exist"""
        with tempfile.TemporaryDirectory() as tmpdir:
            nonexistent_dir = Path(tmpdir) / "nonexistent"
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path(tmpdir) / "config.json"):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    manager = WallpaperManager()
                    manager.wallpaper_dir = nonexistent_dir
                    manager.refresh_wallpaper_list()
                    
                    assert manager.wallpapers == []
    
    def test_refresh_wallpaper_list_finds_images(self):
        """Test that refresh finds image files"""
        with tempfile.TemporaryDirectory() as tmpdir:
            wallpaper_dir = Path(tmpdir) / "wallpapers"
            wallpaper_dir.mkdir()
            
            # Create test image files
            (wallpaper_dir / "test1.jpg").touch()
            (wallpaper_dir / "test2.png").touch()
            (wallpaper_dir / "test3.webp").touch()
            (wallpaper_dir / "not_image.txt").touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path(tmpdir) / "config.json"):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.get_current_wallpaper', return_value=None):
                        manager = WallpaperManager()
                        manager.wallpaper_dir = wallpaper_dir
                        manager.refresh_wallpaper_list()
                        
                        # Should find 3 image files, not the txt file
                        assert len(manager.wallpapers) == 3
                        assert all(w.suffix in ['.jpg', '.png', '.webp'] for w in manager.wallpapers)


class TestTaskManagement:
    """Test scheduled task management"""
    
    def test_is_task_enabled_task_not_found(self):
        """Test checking task status when task doesn't exist"""
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
            from bing_wallpaper_tray import WallpaperManager
            
            with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                with mock.patch('subprocess.run') as mock_run:
                    # Simulate task not found
                    mock_run.return_value.returncode = 1
                    mock_run.return_value.stdout = ""
                    
                    manager = WallpaperManager()
                    result = manager.is_task_enabled()
                    
                    assert result == False
    
    def test_is_task_enabled_task_ready(self):
        """Test checking task status when task is ready"""
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
            from bing_wallpaper_tray import WallpaperManager
            
            with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                with mock.patch('subprocess.run') as mock_run:
                    # Simulate task is ready
                    mock_run.return_value.returncode = 0
                    mock_run.return_value.stdout = b"<Task><Settings><Priority>7</Priority></Settings></Task>"
                    
                    manager = WallpaperManager()
                    result = manager.is_task_enabled()
                    
                    assert result == True


class TestWallpaperInfo:
    """Test wallpaper info display"""
    
    def test_get_current_wallpaper_info_no_wallpapers(self):
        """Test info display when no wallpapers exist"""
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
            from bing_wallpaper_tray import WallpaperManager
            
            with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                    manager = WallpaperManager()
                    manager.wallpapers = []
                    
                    info = manager.get_current_wallpaper_info()
                    assert "No wallpapers found" in info
    
    def test_get_current_wallpaper_info_with_wallpapers(self):
        """Test info display with wallpapers"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test_wallpaper.jpg"
            test_file.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        manager.wallpapers = [test_file]
                        manager.current_wallpaper_index = 0
                        
                        info = manager.get_current_wallpaper_info()
                        assert "test_wallpaper.jpg" in info
                        assert "(1 of 1)" in info


class TestWallpaperNavigation:
    """Test wallpaper navigation with boundary checks"""
    
    def test_next_wallpaper_at_newest(self):
        """Test that next_wallpaper returns False when at newest (index 0)"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(3)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        manager.wallpapers = test_files
                        manager.current_wallpaper_index = 0
                        
                        # Should return False at newest
                        result = manager.next_wallpaper()
                        assert result == False
                        assert manager.current_wallpaper_index == 0
    
    def test_previous_wallpaper_at_oldest(self):
        """Test that previous_wallpaper returns False when at oldest (last index)"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(3)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        manager.wallpapers = test_files
                        manager.current_wallpaper_index = 2  # Last index
                        
                        # Should return False at oldest
                        result = manager.previous_wallpaper()
                        assert result == False
                        assert manager.current_wallpaper_index == 2
    
    def test_next_wallpaper_middle(self):
        """Test that next_wallpaper moves to newer wallpaper in middle"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(3)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        with mock.patch('bing_wallpaper_tray.WallpaperManager.set_wallpaper', return_value=True):
                            manager = WallpaperManager()
                            manager.wallpapers = test_files
                            manager.current_wallpaper_index = 1  # Middle
                            
                            # Should move to newer (index 0)
                            result = manager.next_wallpaper()
                            assert result == True
                            assert manager.current_wallpaper_index == 0
    
    def test_previous_wallpaper_middle(self):
        """Test that previous_wallpaper moves to older wallpaper in middle"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(3)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        with mock.patch('bing_wallpaper_tray.WallpaperManager.set_wallpaper', return_value=True):
                            manager = WallpaperManager()
                            manager.wallpapers = test_files
                            manager.current_wallpaper_index = 1  # Middle
                            
                            # Should move to older (index 2)
                            result = manager.previous_wallpaper()
                            assert result == True
                            assert manager.current_wallpaper_index == 2


class TestJumpToLatest:
    """Test jump to latest wallpaper functionality"""
    
    def test_jump_to_latest_from_middle(self):
        """Test jumping to latest wallpaper from middle of list"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(5)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        with mock.patch('bing_wallpaper_tray.WallpaperManager.set_wallpaper', return_value=True):
                            manager = WallpaperManager()
                            manager.wallpapers = test_files
                            manager.current_wallpaper_index = 3  # Not at latest
                            
                            # Should jump to index 0
                            result = manager.jump_to_latest()
                            assert result == True
                            assert manager.current_wallpaper_index == 0
    
    def test_jump_to_latest_already_at_latest(self):
        """Test that jump_to_latest returns False when already at latest"""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_files = [Path(tmpdir) / f"wallpaper{i}.jpg" for i in range(3)]
            for f in test_files:
                f.touch()
            
            with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
                from bing_wallpaper_tray import WallpaperManager
                
                with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                    with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                        manager = WallpaperManager()
                        manager.wallpapers = test_files
                        manager.current_wallpaper_index = 0  # Already at latest
                        
                        # Should return False
                        result = manager.jump_to_latest()
                        assert result == False
                        assert manager.current_wallpaper_index == 0
    
    def test_jump_to_latest_no_wallpapers(self):
        """Test that jump_to_latest handles no wallpapers"""
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', Path("test_config.json")):
            from bing_wallpaper_tray import WallpaperManager
            
            with mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False):
                with mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
                    manager = WallpaperManager()
                    manager.wallpapers = []
                    
                    # Should return False when no wallpapers
                    result = manager.jump_to_latest()
                    assert result == False


def _make_manager(tmp_path):
    from bing_wallpaper_tray import WallpaperManager
    with mock.patch('bing_wallpaper_tray.CONFIG_FILE', tmp_path / "config.json"), \
         mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False), \
         mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
        (tmp_path / "config.json").write_text("{}", encoding="utf-8")
        return WallpaperManager()


class TestWallpaperSorting:
    def test_sorted_by_bing_date_not_mtime(self, tmp_path):
        """Downloader writes newest first, so the oldest file has the newest mtime"""
        import os
        wp = tmp_path / "wp"
        wp.mkdir()
        names = ["2025-01-17_Newest.jpg", "2025-01-16_Middle.jpg", "2025-01-15_Oldest.jpg"]
        for i, n in enumerate(names):
            f = wp / n
            f.write_bytes(b"x")
            os.utime(f, (1000 + i, 1000 + i))  # oldest image -> latest mtime
        manager = _make_manager(tmp_path)
        manager.wallpaper_dir = wp
        with mock.patch('bing_wallpaper_tray.WallpaperManager.get_current_wallpaper', return_value=None):
            manager.refresh_wallpaper_list()
        assert [p.name for p in manager.wallpapers] == names

    def test_current_wallpaper_matched_case_insensitive(self, tmp_path):
        wp = tmp_path / "wp"
        wp.mkdir()
        for n in ["2025-01-17_A.jpg", "2025-01-16_B.jpg"]:
            (wp / n).write_bytes(b"x")
        manager = _make_manager(tmp_path)
        manager.wallpaper_dir = wp
        current = Path(str(wp / "2025-01-16_B.jpg").upper())
        with mock.patch('bing_wallpaper_tray.WallpaperManager.get_current_wallpaper', return_value=current):
            manager.refresh_wallpaper_list()
        assert manager.current_wallpaper_index == 1

    def test_index_clamped_when_list_shrinks(self, tmp_path):
        wp = tmp_path / "wp"
        wp.mkdir()
        (wp / "2025-01-17_A.jpg").write_bytes(b"x")
        manager = _make_manager(tmp_path)
        manager.wallpaper_dir = wp
        manager.current_wallpaper_index = 5
        with mock.patch('bing_wallpaper_tray.WallpaperManager.get_current_wallpaper', return_value=None):
            manager.refresh_wallpaper_list()
        assert manager.current_wallpaper_index == 0


class TestTaskStateXml:
    ENABLED = (b'<?xml version="1.0" encoding="UTF-16"?>\r\n<Task><Triggers><CalendarTrigger>'
               b'<StartBoundary>2025-01-01T09:00:00</StartBoundary></CalendarTrigger></Triggers>'
               b'<Settings><StartWhenAvailable>true</StartWhenAvailable></Settings></Task>')
    DISABLED = ENABLED.replace(b'<Settings>', b'<Settings><Enabled>false</Enabled>')

    def _check(self, tmp_path, stdout, returncode=0):
        manager = _make_manager(tmp_path)
        with mock.patch('subprocess.run') as run:
            run.return_value.returncode = returncode
            run.return_value.stdout = stdout
            return manager.is_task_enabled()

    def test_enabled(self, tmp_path):
        assert self._check(tmp_path, self.ENABLED) is True

    def test_disabled(self, tmp_path):
        assert self._check(tmp_path, self.DISABLED) is False

    def test_missing_task(self, tmp_path):
        assert self._check(tmp_path, b'', returncode=1) is False

    def test_utf16_output(self, tmp_path):
        assert self._check(tmp_path, self.DISABLED.decode().encode('utf-16')) is False


class TestTaskCreation:
    def test_task_xml_is_valid_and_escaped(self):
        import xml.etree.ElementTree as ET
        from bing_wallpaper_tray import WallpaperManager
        cmd = [r"C:\Program Files\A & B\BingWallpaperDownloader.exe"]
        xml = WallpaperManager.build_task_xml(cmd, "PC\\user")
        root = ET.fromstring(xml.split("\n", 1)[1])  # skip declaration
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        assert root.find(".//t:Exec/t:Command", ns).text == cmd[0]
        assert root.find(".//t:Exec/t:Arguments", ns) is None
        assert root.find(".//t:Principal/t:RunLevel", ns).text == "LeastPrivilege"
        assert root.find(".//t:LogonTrigger/t:UserId", ns).text == "PC\\user"

    def test_task_xml_dev_mode_has_arguments(self):
        import xml.etree.ElementTree as ET
        from bing_wallpaper_tray import WallpaperManager
        xml = WallpaperManager.build_task_xml([r"C:\py\python.exe", r"D:\my repo\bing_wallpaper.py"], "u")
        root = ET.fromstring(xml.split("\n", 1)[1])
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        assert root.find(".//t:Exec/t:Arguments", ns).text == '"D:\\my repo\\bing_wallpaper.py"'

    def test_enable_creates_missing_task(self, tmp_path):
        manager = _make_manager(tmp_path)
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', tmp_path / "config.json"), \
             mock.patch.object(manager, 'task_exists', return_value=False), \
             mock.patch.object(manager, 'create_task', return_value=True) as create, \
             mock.patch('subprocess.run') as run:
            assert manager.enable_auto_download() is True
        create.assert_called_once()
        run.assert_not_called()  # no "/Change /ENABLE" on a missing task
        assert manager.auto_enabled is True

    def test_enable_existing_task_uses_change(self, tmp_path):
        manager = _make_manager(tmp_path)
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', tmp_path / "config.json"), \
             mock.patch.object(manager, 'task_exists', return_value=True), \
             mock.patch.object(manager, 'create_task') as create, \
             mock.patch('subprocess.run') as run:
            run.return_value.returncode = 0
            assert manager.enable_auto_download() is True
        create.assert_not_called()
        assert '/ENABLE' in run.call_args[0][0]

    def test_enable_reports_failure(self, tmp_path):
        manager = _make_manager(tmp_path)
        with mock.patch.object(manager, 'task_exists', return_value=False), \
             mock.patch.object(manager, 'create_task', return_value=False):
            assert manager.enable_auto_download() is False
        assert manager.auto_enabled is False


class TestPerUserSetup:
    def test_user_task_name(self, monkeypatch):
        from bing_wallpaper_tray import user_task_name
        monkeypatch.setenv("USERNAME", "Jürgen")
        assert user_task_name() == "BingWallpaperDownloader_Jürgen"

    def test_resolve_prefers_own_task_over_legacy(self, tmp_path, monkeypatch):
        import bing_wallpaper_tray as t
        monkeypatch.setenv("USERNAME", "anna")
        manager = _make_manager(tmp_path)
        with mock.patch.object(manager, 'task_exists', side_effect=lambda n: True):
            assert manager.resolve_task_name() == "BingWallpaperDownloader_anna"
        with mock.patch.object(manager, 'task_exists',
                               side_effect=lambda n: n == t.LEGACY_TASK_NAME):
            assert manager.resolve_task_name() == "BingWallpaperDownloader"
        with mock.patch.object(manager, 'task_exists', side_effect=lambda n: False):
            assert manager.resolve_task_name() == "BingWallpaperDownloader_anna"

    def test_first_run_creates_config_from_installer_defaults(self, tmp_path, monkeypatch):
        import bing_wallpaper_tray as t
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        (app_dir / "default_config.json").write_text(
            json.dumps({"market": "it-IT", "autostart": True}), encoding="utf-8")
        cfg = tmp_path / "user" / "config.json"
        monkeypatch.setattr(t, "_app_dirs", lambda: [app_dir])
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', cfg), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.task_exists', return_value=False), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'):
            manager = t.WallpaperManager()
        assert manager.first_run is True
        assert manager.config["market"] == "it-IT"
        assert manager.config["autostart"] is True
        assert cfg.exists()

    def _run_setup(self, tmp_path, monkeypatch, defaults, existing):
        import bing_wallpaper_tray as t
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        (app_dir / "default_config.json").write_text(json.dumps(defaults), encoding="utf-8")
        cfg = tmp_path / "config.json"
        cfg.write_text(json.dumps(existing), encoding="utf-8")
        monkeypatch.setattr(t, "_app_dirs", lambda: [app_dir])
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', cfg), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.is_task_enabled', return_value=False), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.task_exists', return_value=False), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.refresh_wallpaper_list'), \
             mock.patch('bing_wallpaper_tray.WallpaperManager.enable_auto_download', return_value=True) as enable, \
             mock.patch('bing_wallpaper_tray.WallpaperManager.delete_task', return_value=True) as delete:
            rc = t.setup_user()
        return rc, json.loads(cfg.read_text(encoding="utf-8")), enable, delete

    def test_setup_user_applies_installer_choices_and_keeps_rest(self, tmp_path, monkeypatch):
        rc, cfg, enable, delete = self._run_setup(
            tmp_path, monkeypatch,
            {"market": "en-GB", "autostart": True},
            {"market": "de-DE", "user_paused": True, "custom": 1})
        assert rc == 0
        assert cfg["market"] == "en-GB"
        assert cfg["user_paused"] is True
        assert cfg["custom"] == 1
        enable.assert_called_once()
        delete.assert_not_called()

    def test_setup_user_without_autostart_removes_own_task(self, tmp_path, monkeypatch):
        rc, _, enable, delete = self._run_setup(
            tmp_path, monkeypatch, {"autostart": False}, {})
        assert rc == 0
        enable.assert_not_called()
        delete.assert_called_once()


class TestSaveConfigRobust:
    def test_save_config_survives_corrupt_file(self, tmp_path):
        manager = _make_manager(tmp_path)
        cfg = tmp_path / "config.json"
        cfg.write_text("{broken", encoding="utf-8")
        manager.config = {"download_folder": "C:\\X"}
        manager.user_paused = True
        with mock.patch('bing_wallpaper_tray.CONFIG_FILE', cfg):
            assert manager.save_config() is True
        saved = json.loads(cfg.read_text(encoding="utf-8"))
        assert saved["download_folder"] == "C:\\X"
        assert saved["user_paused"] is True


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
