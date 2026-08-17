"""
Integration tests — require real network access.
Run separately:  pytest -m integration
Skip during CI:  pytest -m "not integration"
"""
import pytest
from pathlib import Path

from crawler.downloader import VideoDownloader

pytestmark = pytest.mark.integration

# Small public test video (~750KB) — w3schools CDN
SMALL_MP4 = "https://www.w3schools.com/html/mov_bbb.mp4"

# YouTube "Me at the Zoo" — first YouTube video, ~460KB
YOUTUBE_SHORT = "https://www.youtube.com/watch?v=jNQXAC9IVRw"

# Clearly invalid TikTok video ID
TIKTOK_INVALID = "https://www.tiktok.com/@demo_fail_user/video/0000000000000001"


# ── Direct HTTP download ─────────────────────────────────────────────────────

def test_direct_mp4_download_success(sample_config, null_logger, tmp_download_dir):
    """Downloads a real MP4 via HTTP and verifies the file is non-empty."""
    dl = VideoDownloader(sample_config, null_logger)
    result = dl._download_direct(SMALL_MP4)

    assert result.success is True, f"Expected success, got error: {result.error}"
    assert result.method == "direct"
    saved = tmp_download_dir / result.filename
    assert saved.exists(), "File not found in download dir"
    assert saved.stat().st_size > 10_000, "File is suspiciously small"


def test_direct_mp4_auto_method(sample_config, null_logger):
    """auto method detects .mp4 URL and uses direct download (no yt-dlp needed)."""
    sample_config["download"]["method"] = "auto"
    dl = VideoDownloader(sample_config, null_logger)

    result = dl.download(SMALL_MP4)

    assert result["success"] is True
    assert result["method"] == "direct"


# ── YouTube via yt-dlp + Node.js ─────────────────────────────────────────────

def test_youtube_download_with_node_runtime(sample_config, null_logger, tmp_download_dir):
    """
    Downloads 'Me at the Zoo' from YouTube.
    Requires: Python 3.10+ venv with yt-dlp 2024+ and Node.js in PATH.
    """
    pytest.importorskip("yt_dlp", reason="yt-dlp not installed in this env")

    sample_config["download"]["method"] = "ytdlp"
    dl = VideoDownloader(sample_config, null_logger)

    result = dl.download(YOUTUBE_SHORT)

    assert result["success"] is True, f"YouTube download failed: {result['error']}"
    assert result["method"] == "ytdlp"
    saved = tmp_download_dir / result["filename"]
    assert saved.exists()
    assert saved.stat().st_size > 50_000


# ── Failure path ─────────────────────────────────────────────────────────────

def test_invalid_tiktok_url_fails_gracefully(sample_config, null_logger):
    """Invalid TikTok URL must return failure without raising an exception."""
    sample_config["download"]["method"] = "ytdlp"
    dl = VideoDownloader(sample_config, null_logger)

    result = dl.download(TIKTOK_INVALID)

    assert result["success"] is False
    assert result["error"], "Expected a non-empty error message"


# ── Full run (core + downloader) ─────────────────────────────────────────────

def test_full_run_one_pass_one_fail(config_file, sample_config, tmp_download_dir):
    """End-to-end: one real MP4 (pass) + one invalid TikTok (fail)."""
    from crawler.core import CrawlerApp

    links_file = Path(sample_config["paths"]["links_file"])
    links_file.write_text(
        f"{SMALL_MP4}\n{TIKTOK_INVALID}\n",
        encoding="utf-8"
    )

    sample_config["download"]["method"] = "auto"
    sample_config["download"]["max_retries"] = 1

    import yaml, tempfile
    from pathlib import Path as P
    cfg_path = P(config_file)
    with open(cfg_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(sample_config, f)

    app = CrawlerApp(config_path=config_file)
    app.run()

    assert len(app._failed) == 1
    assert "tiktok" in app._failed[0]

    downloaded = [
        f for f in tmp_download_dir.iterdir()
        if f.is_file() and f.suffix in (".mp4", ".webm", ".mkv")
    ]
    assert len(downloaded) >= 1, "Expected at least one downloaded video"
