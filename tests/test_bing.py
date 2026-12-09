# -*- coding: utf-8 -*-
"""
Unit tests for the download core (bingwallpaper.bing), the config loading
(bingwallpaper.config) and the download CLI (bingwallpaper.cli)
"""
import json
import tempfile
from pathlib import Path
from unittest import mock

import pytest

# Import functions to test
from bingwallpaper.config import load_config
from bingwallpaper.bing import (
    sanitize,
    extract_slug,
    date_from_img,
    build_filename,
    guess_ext_from_ct,
    build_candidate_urls
)


class TestConfigLoading:
    """Test configuration file loading"""
    
    def test_load_config_file_not_exists(self, monkeypatch):
        """Test loading config when file doesn't exist - should create default config"""
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_config = Path(tmpdir) / "nonexistent" / "config.json"
            monkeypatch.setattr("bingwallpaper.config.CONFIG_FILE", fake_config)
            
            config = load_config()
            # Should return default config with all required fields
            assert "download_folder" in config
            assert "market" in config
            assert "fallback_markets" in config
            assert "resolution" in config
            assert "image_count" in config
            assert "set_latest" in config
            assert "file_mode" in config
            assert "name_mode" in config
            # Verify the config file was created
            assert fake_config.exists()
    
    def test_load_config_valid_json(self, monkeypatch):
        """Test loading valid config file"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = Path(tmpdir) / "config"
            config_dir.mkdir()
            config_file = config_dir / "config.json"
            
            test_config = {
                "download_folder": "C:\\Test\\Path",
                "market": "en-US",
                "image_count": 5
            }
            config_file.write_text(json.dumps(test_config), encoding='utf-8')
            
            monkeypatch.setattr("bingwallpaper.config.CONFIG_FILE", config_file)
            
            config = load_config()
            assert config == test_config
            assert config["market"] == "en-US"
            assert config["image_count"] == 5
    
    def test_load_config_invalid_json(self, monkeypatch):
        """Test loading invalid JSON returns empty dict"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_dir = Path(tmpdir) / "config"
            config_dir.mkdir()
            config_file = config_dir / "config.json"
            
            config_file.write_text("invalid json {{{", encoding='utf-8')
            
            monkeypatch.setattr("bingwallpaper.config.CONFIG_FILE", config_file)
            
            config = load_config()
            assert config == {}


class TestSanitize:
    """Test filename sanitization"""
    
    def test_sanitize_removes_invalid_chars(self):
        """Test that invalid filename characters are replaced"""
        result = sanitize('test<>:"/\\|?*file')
        assert '<' not in result
        assert '>' not in result
        assert ':' not in result
        assert '"' not in result
        assert '/' not in result
        assert '\\' not in result
        assert '|' not in result
        assert '?' not in result
        assert '*' not in result
    
    def test_sanitize_normal_string(self):
        """Test that normal strings are unchanged"""
        result = sanitize('normal_filename_123')
        assert result == 'normal_filename_123'
    
    def test_sanitize_strips_whitespace(self):
        """Test that leading/trailing whitespace is removed"""
        result = sanitize('  test file  ')
        assert result == 'test file'


class TestExtractSlug:
    """Test slug extraction from image metadata"""
    
    def test_extract_slug_with_ohr(self):
        """Test extracting slug from OHR-style URL"""
        img = {"urlbase": "/th?id=OHR.Waterfall_DE-de12345"}
        result = extract_slug(img)
        assert result == "Waterfall"
    
    def test_extract_slug_without_ohr(self):
        """Test extracting slug from non-OHR URL"""
        img = {"urlbase": "/th?id=something/MyImage_test"}
        result = extract_slug(img)
        # Should return part after last /
        assert "MyImage" in result
    
    def test_extract_slug_with_underscore(self):
        """Test that slug stops at first underscore"""
        img = {"urlbase": "/th?id=OHR.TestImage_EN_US_1234"}
        result = extract_slug(img)
        assert result == "TestImage"
    
    def test_extract_slug_empty_urlbase(self):
        """Test handling of empty urlbase"""
        img = {"urlbase": ""}
        result = extract_slug(img)
        assert result == "unknown"


class TestDateFromImg:
    """Test date extraction from image metadata"""
    
    def test_date_from_img_valid(self):
        """Test valid date parsing"""
        img = {"startdate": "20250117"}
        result = date_from_img(img)
        assert result == "2025-01-17"
    
    def test_date_from_img_invalid(self):
        """Test invalid date returns 'unknown' when no index provided"""
        img = {"startdate": "invalid"}
        result = date_from_img(img)
        # Should return 'unknown' when parsing fails and no fallback index
        assert result == "unknown"
    
    def test_date_from_img_invalid_with_index(self):
        """Test invalid date uses fallback index to estimate date"""
        from datetime import datetime, timedelta
        img = {"startdate": "invalid"}
        result = date_from_img(img, fallback_idx=2)
        # Should estimate date as 2 days ago
        expected = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
        assert result == expected
    
    def test_date_from_img_missing(self):
        """Test missing date field returns 'unknown' when no index provided"""
        img = {}
        result = date_from_img(img)
        # Should return 'unknown' when no startdate and no fallback index
        assert result == "unknown"
    
    def test_date_from_img_missing_with_index(self):
        """Test missing date uses fallback index to estimate date"""
        from datetime import datetime, timedelta
        img = {}
        result = date_from_img(img, fallback_idx=0)
        # Should estimate date as today
        expected = datetime.now().strftime("%Y-%m-%d")
        assert result == expected


class TestGuessExtFromCt:
    """Test content-type to extension conversion"""
    
    def test_guess_ext_jpeg(self):
        """Test JPEG content type"""
        assert guess_ext_from_ct("image/jpeg") == ".jpg"
        assert guess_ext_from_ct("image/jpg") == ".jpg"
    
    def test_guess_ext_png(self):
        """Test PNG content type"""
        assert guess_ext_from_ct("image/png") == ".png"
    
    def test_guess_ext_webp(self):
        """Test WebP content type"""
        assert guess_ext_from_ct("image/webp") == ".webp"
    
    def test_guess_ext_bmp(self):
        """Test BMP content type"""
        assert guess_ext_from_ct("image/bmp") == ".bmp"
    
    def test_guess_ext_unknown(self):
        """Test unknown content type defaults to jpg"""
        assert guess_ext_from_ct("image/unknown") == ".jpg"
        assert guess_ext_from_ct(None) == ".jpg"
        assert guess_ext_from_ct("") == ".jpg"


class TestBuildFilename:
    """Test filename building from image metadata"""
    
    def test_build_filename_slug_mode(self):
        """Test filename generation in slug mode"""
        img = {
            "urlbase": "/th?id=OHR.TestImage_EN_US",
            "startdate": "20250117"
        }
        result = build_filename(img, "image/jpeg", name_mode="slug")
        assert result == "2025-01-17_TestImage.jpg"
    
    def test_build_filename_title_mode(self):
        """Test filename generation in title mode"""
        img = {
            "title": "Beautiful Sunset",
            "startdate": "20250117"
        }
        result = build_filename(img, "image/jpeg", name_mode="title")
        assert result == "2025-01-17_Beautiful Sunset.jpg"
    
    def test_build_filename_sanitizes(self):
        """Test that filename is sanitized"""
        img = {
            "title": "Test<>:File",
            "startdate": "20250117"
        }
        result = build_filename(img, "image/jpeg", name_mode="title")
        assert '<' not in result
        assert '>' not in result
        assert ':' not in result
    
    def test_build_filename_png(self):
        """Test filename with PNG extension"""
        img = {
            "urlbase": "/th?id=OHR.TestImage",
            "startdate": "20250117"
        }
        result = build_filename(img, "image/png", name_mode="slug")
        assert result.endswith(".png")


class TestBuildCandidateUrls:
    """Test URL candidate generation"""
    
    def test_build_candidate_urls_basic(self):
        """Test basic URL generation"""
        img = {
            "url": "/test.jpg",
            "urlbase": "/th?id=OHR.Test"
        }
        preferred_res = ["UHD", "1920x1080"]
        
        urls = build_candidate_urls(img, preferred_res)
        
        assert len(urls) > 0
        assert any("test.jpg" in url for url in urls)
    
    def test_build_candidate_urls_with_resolutions(self):
        """Test URL generation includes all resolutions"""
        img = {
            "urlbase": "/th?id=OHR.Test"
        }
        preferred_res = ["3840x2160", "1920x1080"]
        
        urls = build_candidate_urls(img, preferred_res)
        
        # Should include URLs with resolution suffixes
        assert any("3840x2160" in url for url in urls)
        assert any("1920x1080" in url for url in urls)
    
    def test_build_candidate_urls_includes_extensions(self):
        """Test URL generation includes multiple extensions"""
        img = {
            "urlbase": "/th?id=OHR.Test"
        }
        preferred_res = ["1920x1080"]
        
        urls = build_candidate_urls(img, preferred_res)
        
        # Should try multiple extensions
        url_string = " ".join(urls)
        assert ".jpg" in url_string
        assert ".png" in url_string
        assert ".webp" in url_string
    
    def test_build_candidate_urls_deduplicates(self):
        """Test that duplicate URLs are removed"""
        img = {
            "url": "/test.jpg",
            "urlbase": "/test"
        }
        preferred_res = ["UHD"]
        
        urls = build_candidate_urls(img, preferred_res)
        
        # Check no duplicates
        assert len(urls) == len(set(urls))
    
    def test_build_candidate_urls_no_url(self):
        """Test URL generation with only urlbase"""
        img = {
            "urlbase": "/th?id=OHR.Test"
        }
        preferred_res = ["1920x1080"]
        
        urls = build_candidate_urls(img, preferred_res)
        
        assert len(urls) > 0
        assert all("bing.com" in url for url in urls)


class TestCandidateOrder:
    """Regression: the API 'url' (always 1920x1080) must not win over preferred resolutions"""

    def test_preferred_resolution_before_default_url(self):
        img = {
            "url": "/th?id=OHR.Test_DE-DE123_1920x1080.jpg&rf=LaDigue_1920x1080.jpg&pid=hp",
            "urlbase": "/th?id=OHR.Test_DE-DE123",
        }
        urls = build_candidate_urls(img, ["UHD", "1920x1080"])
        assert urls[0] == "https://www.bing.com/th?id=OHR.Test_DE-DE123_UHD.jpg"
        assert urls[-1].endswith("pid=hp")


class TestConfigBom:
    def test_load_config_with_utf8_bom(self, monkeypatch, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_bytes(b"\xef\xbb\xbf" + json.dumps({"download_folder": "C:\\J\u00fcrgen"}).encode("utf-8"))
        monkeypatch.setattr("bingwallpaper.config.CONFIG_FILE", config_file)
        assert load_config() == {"download_folder": "C:\\J\u00fcrgen"}

    def test_load_config_non_object(self, monkeypatch, tmp_path):
        config_file = tmp_path / "config.json"
        config_file.write_text("[1, 2]", encoding="utf-8")
        monkeypatch.setattr("bingwallpaper.config.CONFIG_FILE", config_file)
        assert load_config() == {}


class TestMainDownloadFlow:
    """main() with mocked network"""

    IMGS = [
        {"startdate": "20250117", "urlbase": "/th?id=OHR.Newest_DE-DE1", "url": "/a.jpg"},
        {"startdate": "20250116", "urlbase": "/th?id=OHR.Older_DE-DE2", "url": "/b.jpg"},
    ]

    def _run(self, monkeypatch, tmp_path, argv, download=None):
        from bingwallpaper import bing, cli, config, desktop
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({"set_latest": False}), encoding="utf-8")
        monkeypatch.setattr(config, "CONFIG_FILE", config_file)
        monkeypatch.setattr(bing, "fetch_images_json", lambda mkt, idx, n: list(self.IMGS))
        dl = mock.Mock(side_effect=download or (lambda urls: (b"x" * 20000, "image/jpeg")))
        monkeypatch.setattr(bing, "download_first", dl)
        set_wp = mock.Mock()
        monkeypatch.setattr(desktop, "set_wallpaper", set_wp)
        rc = cli.main(["--out", str(tmp_path / "out")] + argv)
        return rc, dl, set_wp

    def test_downloads_and_names_files(self, monkeypatch, tmp_path):
        rc, dl, _ = self._run(monkeypatch, tmp_path, [])
        assert rc == 0
        assert dl.call_count == 2
        names = sorted(p.name for p in (tmp_path / "out").iterdir())
        assert names == ["2025-01-16_Older.jpg", "2025-01-17_Newest.jpg"]

    def test_skip_mode_does_not_redownload_existing(self, monkeypatch, tmp_path):
        out = tmp_path / "out"
        out.mkdir()
        (out / "2025-01-17_Newest.jpg").write_bytes(b"old")
        rc, dl, _ = self._run(monkeypatch, tmp_path, ["--mode", "skip"])
        assert rc == 0
        assert dl.call_count == 1  # only the missing one
        assert (out / "2025-01-17_Newest.jpg").read_bytes() == b"old"

    def test_set_latest_uses_newest_image(self, monkeypatch, tmp_path):
        rc, _, set_wp = self._run(monkeypatch, tmp_path, ["--set-latest"])
        assert rc == 0
        set_wp.assert_called_once()
        assert set_wp.call_args[0][0].name == "2025-01-17_Newest.jpg"

    def test_failed_image_keeps_bing_index_for_date(self, monkeypatch, tmp_path):
        calls = {"n": 0}

        def flaky(urls):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("boom")
            return b"x" * 20000, "image/jpeg"

        rc, _, set_wp = self._run(monkeypatch, tmp_path, ["--set-latest"], download=flaky)
        assert rc == 0
        assert [p.name for p in (tmp_path / "out").iterdir()] == ["2025-01-16_Older.jpg"]
        assert set_wp.call_args[0][0].name == "2025-01-16_Older.jpg"

    def test_no_leftover_temp_files(self, monkeypatch, tmp_path):
        self._run(monkeypatch, tmp_path, [])
        assert not any(p.name.startswith(".tmp_") for p in (tmp_path / "out").iterdir())


class TestInstallerDefaults:
    def test_new_config_uses_installer_defaults(self, monkeypatch, tmp_path):
        from bingwallpaper import config, paths
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        (app_dir / "default_config.json").write_text(
            json.dumps({"market": "fr-FR", "download_folder": "", "autostart": True}), encoding="utf-8")
        cfg = tmp_path / "user" / "config.json"
        monkeypatch.setattr(config, "CONFIG_FILE", cfg)
        monkeypatch.setattr(paths, "app_dirs", lambda: [app_dir])
        loaded = load_config()
        assert loaded["market"] == "fr-FR"
        assert loaded["file_mode"] == "skip"  # built-in default
        assert json.loads(cfg.read_text(encoding="utf-8"))["market"] == "fr-FR"

    def test_existing_config_not_touched(self, monkeypatch, tmp_path):
        from bingwallpaper import config, paths
        app_dir = tmp_path / "app"
        app_dir.mkdir()
        (app_dir / "default_config.json").write_text(json.dumps({"market": "fr-FR"}), encoding="utf-8")
        cfg = tmp_path / "config.json"
        cfg.write_text(json.dumps({"market": "en-GB"}), encoding="utf-8")
        monkeypatch.setattr(config, "CONFIG_FILE", cfg)
        monkeypatch.setattr(paths, "app_dirs", lambda: [app_dir])
        assert load_config() == {"market": "en-GB"}

    def test_resolve_download_folder(self, monkeypatch):
        from bingwallpaper.paths import resolve_download_folder, get_pictures_folder
        assert resolve_download_folder("") == get_pictures_folder() / "BingWallpapers"
        assert resolve_download_folder(None) == get_pictures_folder() / "BingWallpapers"
        monkeypatch.setenv("BWTEST", r"D:\Shared")
        assert resolve_download_folder(r"%BWTEST%\Bing") == Path(r"D:\Shared\Bing")

    def test_pictures_folder_is_real_folder(self):
        from bingwallpaper.paths import get_pictures_folder
        assert get_pictures_folder().is_dir()


class TestConfigCreation:
    def test_first_run_writes_config_atomically(self, monkeypatch, tmp_path):
        from bingwallpaper import config, paths
        cfg = tmp_path / "user" / "config.json"
        monkeypatch.setattr(config, "CONFIG_FILE", cfg)
        monkeypatch.setattr(paths, "app_dirs", lambda: [])
        loaded, created = config.load_or_create()
        assert created is True
        assert loaded == config.DEFAULTS
        assert json.loads(cfg.read_text(encoding="utf-8")) == config.DEFAULTS
        assert [p.name for p in cfg.parent.iterdir()] == ["config.json"]  # no .tmp left

    def test_unreadable_config_is_not_overwritten(self, monkeypatch, tmp_path):
        from bingwallpaper import config
        cfg = tmp_path / "config.json"
        cfg.write_text("{broken", encoding="utf-8")
        monkeypatch.setattr(config, "CONFIG_FILE", cfg)
        assert config.load_or_create() == ({}, False)
        assert cfg.read_text(encoding="utf-8") == "{broken"


class TestIntegration:
    """Integration tests for main workflow"""
    
    def test_config_file_location(self, monkeypatch, tmp_path):
        """Test that config file path is constructed correctly"""
        import importlib
        from bingwallpaper import config
        monkeypatch.setenv("APPDATA", str(tmp_path / "test_appdata"))
        try:
            # Re-import after patching the environment
            importlib.reload(config)
            expected_path = tmp_path / "test_appdata" / "BingWallpaperDownloader" / "config.json"
            assert str(config.CONFIG_FILE) == str(expected_path)
        finally:
            monkeypatch.undo()
            importlib.reload(config)


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
