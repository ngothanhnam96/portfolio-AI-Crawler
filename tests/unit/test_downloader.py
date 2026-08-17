"""
Unit tests — crawler/downloader.py
All network and subprocess calls are mocked.
"""
import subprocess
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from crawler.downloader import DownloadResult, VideoDownloader


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def downloader(sample_config, null_logger):
    """VideoDownloader with yt-dlp mocked as available."""
    with patch.object(VideoDownloader, "_check_ytdlp", return_value=True):
        dl = VideoDownloader(sample_config, null_logger)
    dl._ytdlp_ok = True
    return dl


@pytest.fixture
def downloader_no_ytdlp(sample_config, null_logger):
    """VideoDownloader where yt-dlp is NOT available."""
    with patch.object(VideoDownloader, "_check_ytdlp", return_value=False):
        dl = VideoDownloader(sample_config, null_logger)
    dl._ytdlp_ok = False
    return dl


# ── DownloadResult ────────────────────────────────────────────────────────────

class TestDownloadResult:
    def test_success_to_dict(self):
        r = DownloadResult(True, filename="video.mp4", method="ytdlp")
        assert r.to_dict() == {
            "success": True, "filename": "video.mp4",
            "method": "ytdlp", "error": "",
        }

    def test_failure_to_dict(self):
        r = DownloadResult(False, error="network error", method="coccoc")
        d = r.to_dict()
        assert d["success"] is False
        assert d["error"] == "network error"

    def test_default_fields_are_empty_strings(self):
        r = DownloadResult(True)
        assert r.filename == ""
        assert r.method == ""
        assert r.error == ""


# ── _is_direct_video_url ─────────────────────────────────────────────────────

class TestIsDirectVideoUrl:
    @pytest.mark.parametrize("url,expected", [
        ("https://cdn.example.com/clip.mp4", True),
        ("https://cdn.example.com/clip.webm", True),
        ("https://cdn.example.com/stream.m3u8", True),
        ("https://cdn.example.com/video.flv", True),
        ("https://cdn.example.com/clip.mp4?token=xyz&t=1", True),
        ("https://www.youtube.com/watch?v=abc123", False),
        ("https://www.tiktok.com/@user/video/99999", False),
        ("https://example.com/page.html", False),
        # Tricky: extension in path segment, not at end
        ("https://example.com/mp4/page", False),
    ])
    def test_detection(self, url, expected):
        assert VideoDownloader._is_direct_video_url(url) is expected


# ── _snapshot_dir ─────────────────────────────────────────────────────────────

class TestSnapshotDir:
    def test_empty_directory(self, downloader):
        assert downloader._snapshot_dir() == set()

    def test_lists_file_names(self, downloader, tmp_download_dir):
        (tmp_download_dir / "a.mp4").write_text("x")
        (tmp_download_dir / "b.webm").write_text("x")
        assert downloader._snapshot_dir() == {"a.mp4", "b.webm"}

    def test_ignores_subdirectories(self, downloader, tmp_download_dir):
        (tmp_download_dir / "sub").mkdir()
        (tmp_download_dir / "video.mp4").write_text("x")
        assert downloader._snapshot_dir() == {"video.mp4"}


# ── _wait_for_new_file ────────────────────────────────────────────────────────

class TestWaitForNewFile:
    def test_detects_completed_file(self, downloader, tmp_download_dir):
        (tmp_download_dir / "video.mp4").write_text("data")
        result = downloader._wait_for_new_file(set(), timeout=5, method="ytdlp")
        assert result.success is True
        assert result.filename == "video.mp4"
        assert result.method == "ytdlp"

    def test_detects_crdownload_as_in_progress(self, downloader, tmp_download_dir):
        (tmp_download_dir / "video.crdownload").write_text("partial")
        result = downloader._wait_for_new_file(set(), timeout=5, method="coccoc")
        assert result.success is True
        assert "crdownload" in result.filename

    def test_prefers_completed_over_crdownload(self, downloader, tmp_download_dir):
        (tmp_download_dir / "video.crdownload").write_text("partial")
        (tmp_download_dir / "audio.webm").write_text("done")
        result = downloader._wait_for_new_file(set(), timeout=5, method="test")
        assert result.success is True
        assert result.filename == "audio.webm"

    def test_existing_files_not_counted(self, downloader, tmp_download_dir):
        (tmp_download_dir / "old.mp4").write_text("old")
        before = downloader._snapshot_dir()   # captures old.mp4
        result = downloader._wait_for_new_file(before, timeout=1, method="test")
        assert result.success is False

    def test_timeout_returns_failure(self, downloader):
        result = downloader._wait_for_new_file(set(), timeout=1, method="test")
        assert result.success is False
        assert "1" in result.error   # mentions the timeout value

    def test_file_appears_after_short_delay(self, downloader, tmp_download_dir):
        """File created 0.3s into a 3s window → should succeed."""
        import threading

        def create_file():
            time.sleep(0.3)
            (tmp_download_dir / "delayed.mp4").write_text("data")

        threading.Thread(target=create_file, daemon=True).start()
        result = downloader._wait_for_new_file(set(), timeout=3, method="test")
        assert result.success is True
        assert result.filename == "delayed.mp4"


# ── _download_ytdlp ───────────────────────────────────────────────────────────

class TestDownloadYtDlp:
    def test_unavailable_returns_error(self, downloader_no_ytdlp):
        result = downloader_no_ytdlp._download_ytdlp("https://youtube.com/watch?v=x")
        assert result.success is False
        assert result.method == "ytdlp"

    def test_success_detects_new_file(self, downloader, tmp_download_dir):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = iter(["[download] 100% of 1.00MiB"])

        def fake_wait(*args, **kwargs):
            (tmp_download_dir / "Me at the zoo.webm").write_text("video")

        mock_proc.wait = fake_wait

        with patch("subprocess.Popen", return_value=mock_proc):
            result = downloader._download_ytdlp("https://youtube.com/watch?v=abc")

        assert result.success is True
        assert result.method == "ytdlp"
        assert "zoo" in result.filename

    def test_non_zero_returncode_is_failure(self, downloader):
        mock_proc = MagicMock()
        mock_proc.returncode = 1
        mock_proc.stdout = iter(["ERROR: [youtube] No formats found"])
        mock_proc.wait = MagicMock()

        with patch("subprocess.Popen", return_value=mock_proc):
            result = downloader._download_ytdlp("https://youtube.com/watch?v=bad")

        assert result.success is False
        assert result.method == "ytdlp"

    def test_timeout_kills_process_and_returns_failure(self, downloader):
        mock_proc = MagicMock()
        mock_proc.stdout = iter([])
        mock_proc.wait.side_effect = subprocess.TimeoutExpired(cmd="yt-dlp", timeout=1)

        with patch("subprocess.Popen", return_value=mock_proc):
            result = downloader._download_ytdlp("https://example.com")

        assert result.success is False
        assert "timeout" in result.error.lower()
        mock_proc.kill.assert_called_once()

    def test_yt_dlp_cmd_includes_js_runtime(self, downloader):
        """Verify --js-runtimes node is passed so YouTube signature works."""
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = iter([])
        mock_proc.wait = MagicMock()

        captured_cmd = []

        def fake_popen(cmd, **kwargs):
            captured_cmd.extend(cmd)
            return mock_proc

        with patch("subprocess.Popen", side_effect=fake_popen):
            downloader._download_ytdlp("https://youtube.com/watch?v=x")

        assert "--js-runtimes" in captured_cmd
        assert "node" in captured_cmd


# ── _download_direct ─────────────────────────────────────────────────────────

class TestDownloadDirect:
    def test_success_writes_file(self, downloader, tmp_download_dir):
        import io
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.iter_content.return_value = iter([b"fake video data"])
        mock_response.headers = {"content-length": "15"}
        mock_response.raise_for_status = MagicMock()

        with patch("requests.get", return_value=mock_response):
            result = downloader._download_direct("https://example.com/test.mp4")

        assert result.success is True
        assert result.method == "direct"
        saved = tmp_download_dir / result.filename
        assert saved.exists()
        assert saved.read_bytes() == b"fake video data"

    def test_empty_response_is_failure(self, downloader):
        mock_response = MagicMock()
        mock_response.iter_content.return_value = iter([])
        mock_response.headers = {}
        mock_response.raise_for_status = MagicMock()

        with patch("requests.get", return_value=mock_response):
            result = downloader._download_direct("https://example.com/empty.mp4")

        assert result.success is False

    def test_http_error_returns_failure(self, downloader):
        import requests as req
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = req.exceptions.HTTPError("404")

        with patch("requests.get", return_value=mock_response):
            result = downloader._download_direct("https://example.com/missing.mp4")

        assert result.success is False


# ── download() routing ────────────────────────────────────────────────────────

class TestDownloadRouting:
    def test_auto_uses_direct_for_mp4_url(self, downloader):
        with patch.object(downloader, "_download_direct",
                          return_value=DownloadResult(True, filename="v.mp4", method="direct")) as m:
            result = downloader.download("https://cdn.example.com/v.mp4")
        m.assert_called_once()
        assert result["method"] == "direct"

    def test_auto_skips_direct_for_youtube(self, downloader):
        with patch.object(downloader, "_download_direct") as m_direct, \
             patch.object(downloader, "_download_ytdlp",
                          return_value=DownloadResult(True, filename="v.mp4", method="ytdlp")):
            downloader.download("https://www.youtube.com/watch?v=abc")
        m_direct.assert_not_called()

    def test_auto_falls_back_when_direct_fails(self, downloader):
        with patch.object(downloader, "_download_direct",
                          return_value=DownloadResult(False, error="net err")):
            with patch.object(downloader, "_download_ytdlp",
                              return_value=DownloadResult(True, filename="v.mp4", method="ytdlp")) as m_yt:
                result = downloader.download("https://cdn.example.com/v.mp4")
        m_yt.assert_called_once()
        assert result["success"] is True

    def test_method_ytdlp_never_calls_direct(self, downloader):
        downloader.config["download"]["method"] = "ytdlp"
        with patch.object(downloader, "_download_direct") as m_direct, \
             patch.object(downloader, "_download_ytdlp",
                          return_value=DownloadResult(True, method="ytdlp")):
            downloader.download("https://cdn.example.com/v.mp4")
        m_direct.assert_not_called()

    def test_method_coccoc_never_calls_ytdlp(self, downloader):
        downloader.config["download"]["method"] = "coccoc"
        with patch.object(downloader, "_download_coccoc",
                          return_value=DownloadResult(True, method="coccoc")) as m_cc, \
             patch.object(downloader, "_download_ytdlp") as m_yt:
            downloader.download("https://youtube.com/watch?v=x")
        m_yt.assert_not_called()
        m_cc.assert_called_once()
