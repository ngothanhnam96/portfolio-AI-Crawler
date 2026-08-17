"""
Unit tests — crawler/core.py
All I/O and network calls are mocked.
"""
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest
import yaml

from crawler.core import CrawlerApp


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def app(config_file):
    """CrawlerApp built from a real YAML config in tmp_path."""
    return CrawlerApp(config_path=config_file)


def _write_links(app, content: str):
    Path(app.config["paths"]["links_file"]).write_text(content, encoding="utf-8")


def _make_result(success=True, filename="video.mp4", method="ytdlp", error=""):
    return {"success": success, "filename": filename, "method": method, "error": error}


# ── _load_config ─────────────────────────────────────────────────────────────

class TestLoadConfig:
    def test_raises_for_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            CrawlerApp(config_path=str(tmp_path / "ghost.yaml"))

    def test_loads_valid_yaml(self, app, sample_config):
        assert app.config["download"]["max_retries"] == sample_config["download"]["max_retries"]


# ── read_links ────────────────────────────────────────────────────────────────

class TestReadLinks:
    def test_reads_valid_https_links(self, app):
        _write_links(app, "https://youtube.com/watch?v=a\nhttps://tiktok.com/@u/1\n")
        links = app.read_links()
        assert links == ["https://youtube.com/watch?v=a", "https://tiktok.com/@u/1"]

    def test_reads_valid_http_links(self, app):
        _write_links(app, "http://example.com/video.mp4\n")
        assert app.read_links() == ["http://example.com/video.mp4"]

    def test_skips_comment_lines(self, app):
        _write_links(app, "# comment\nhttps://youtube.com/watch?v=a\n# another\n")
        assert len(app.read_links()) == 1

    def test_skips_blank_lines(self, app):
        _write_links(app, "\n\nhttps://youtube.com/watch?v=a\n\n")
        assert len(app.read_links()) == 1

    def test_skips_non_http_urls(self, app):
        _write_links(app, "ftp://example.com/v\nnot-a-url\nhttps://ok.com/v\n")
        links = app.read_links()
        assert len(links) == 1
        assert links[0] == "https://ok.com/v"

    def test_returns_empty_when_file_missing(self, app):
        # links.txt not created → must return []
        assert app.read_links() == []

    def test_returns_empty_for_all_comments(self, app):
        _write_links(app, "# just comments\n# nothing else\n")
        assert app.read_links() == []

    def test_strips_trailing_whitespace(self, app):
        _write_links(app, "https://youtube.com/watch?v=a   \n")
        links = app.read_links()
        assert links[0] == "https://youtube.com/watch?v=a"


# ── _process_one ─────────────────────────────────────────────────────────────

class TestProcessOne:
    def test_succeeds_on_first_attempt(self, app):
        dl = MagicMock()
        dl.download.return_value = _make_result(success=True)

        result = app._process_one(1, 1, "https://example.com", dl)

        assert result["success"] is True
        assert dl.download.call_count == 1

    def test_retries_and_succeeds_second_attempt(self, app):
        dl = MagicMock()
        dl.download.side_effect = [
            _make_result(success=False, error="net err"),
            _make_result(success=True),
        ]

        result = app._process_one(1, 1, "https://example.com", dl)

        assert result["success"] is True
        assert dl.download.call_count == 2

    def test_exhausts_all_retries_on_persistent_failure(self, app):
        dl = MagicMock()
        dl.download.return_value = _make_result(success=False, error="always fails")

        result = app._process_one(1, 1, "https://example.com", dl)

        max_retries = app.config["download"]["max_retries"]
        assert result["success"] is False
        assert dl.download.call_count == max_retries

    def test_no_extra_call_after_success(self, app):
        dl = MagicMock()
        dl.download.return_value = _make_result(success=True)

        app._process_one(1, 5, "https://example.com", dl)

        assert dl.download.call_count == 1


# ── _append_failed_log ────────────────────────────────────────────────────────

class TestAppendFailedLog:
    def _setup_logs_dir(self, app):
        Path(app.config["paths"]["log_dir"]).mkdir(parents=True, exist_ok=True)

    def test_creates_file_and_writes_link(self, app):
        self._setup_logs_dir(app)
        app._append_failed_log("https://fail.com/v", "timeout")
        content = Path(app.config["paths"]["failed_links_file"]).read_text("utf-8")
        assert "https://fail.com/v" in content
        assert "timeout" in content

    def test_appends_multiple_entries(self, app):
        self._setup_logs_dir(app)
        app._append_failed_log("https://a.com", "err1")
        app._append_failed_log("https://b.com", "err2")
        content = Path(app.config["paths"]["failed_links_file"]).read_text("utf-8")
        assert "a.com" in content
        assert "b.com" in content

    def test_each_entry_has_timestamp(self, app):
        self._setup_logs_dir(app)
        app._append_failed_log("https://x.com", "e")
        content = Path(app.config["paths"]["failed_links_file"]).read_text("utf-8")
        # Timestamp format: 2026-08-12 ...
        import re
        assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", content)

    def test_creates_parent_dirs_if_missing(self, sample_config, tmp_path):
        """_append_failed_log must mkdir -p a path that didn't exist yet."""
        import yaml
        # Use a nested path the logger will never touch
        nested = tmp_path / "extra" / "deep" / "failed.txt"
        sample_config["paths"]["failed_links_file"] = str(nested)
        cfg_path = tmp_path / "cfg2.yaml"
        with open(cfg_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(sample_config, f)
        app2 = CrawlerApp(config_path=str(cfg_path))
        assert not nested.parent.exists()
        app2._append_failed_log("https://x.com", "err")
        assert nested.exists()


# ── run() integration smoke test ─────────────────────────────────────────────

class TestRunSmoke:
    def test_run_with_no_links_exits_cleanly(self, app):
        """No links file → run() logs error and returns without crashing."""
        app.run()   # must not raise

    def test_run_counts_success_and_failure(self, app):
        _write_links(app, "https://pass.com/v\nhttps://fail.com/v\n")

        # max_retries=2 → fail link gets called twice; supply enough side_effects
        outcomes = [
            _make_result(success=True, filename="pass.mp4"),
            _make_result(success=False, error="net err"),
            _make_result(success=False, error="net err"),   # retry
        ]

        with patch("crawler.core.VideoDownloader") as MockDL:
            instance = MockDL.return_value
            instance.download.side_effect = outcomes
            app.run()

        assert len(app._failed) == 1
        assert app._failed[0] == "https://fail.com/v"

    def test_failed_links_written_to_file(self, app):
        _write_links(app, "https://fail.com/v\n")

        with patch("crawler.core.VideoDownloader") as MockDL:
            instance = MockDL.return_value
            instance.download.return_value = _make_result(
                success=False, error="blocked"
            )
            app.run()

        failed_path = Path(app.config["paths"]["failed_links_file"])
        assert failed_path.exists()
        assert "fail.com" in failed_path.read_text("utf-8")
