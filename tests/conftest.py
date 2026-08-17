"""Shared pytest fixtures for all test scopes."""
import logging
import yaml
import pytest
from pathlib import Path


# ── Keep logger clean between tests ──────────────────────────────────────────

def _clear_crawler_logger():
    log = logging.getLogger("coccoc_crawler")
    for h in log.handlers[:]:
        try:
            h.close()
        except Exception:
            pass
    log.handlers.clear()


@pytest.fixture(autouse=True)
def reset_crawler_logger():
    _clear_crawler_logger()
    yield
    _clear_crawler_logger()


# ── Common fixtures ───────────────────────────────────────────────────────────

@pytest.fixture
def tmp_download_dir(tmp_path):
    d = tmp_path / "downloads"
    d.mkdir()
    return d


@pytest.fixture
def sample_config(tmp_download_dir, tmp_path):
    return {
        "browser": {
            "coccoc_path": "",
            "driver_path": "",
            "window_width": 1280,
            "window_height": 800,
            "headless": False,
        },
        "download": {
            "method": "auto",
            "download_dir": str(tmp_download_dir),
            "max_retries": 2,
            "retry_delay": 0,       # zero so unit tests are instant
            "page_load_timeout": 10,
            "video_detect_timeout": 2,
            "confirm_timeout": 5,
            "download_timeout": 30,
        },
        "paths": {
            "links_file": str(tmp_path / "links.txt"),
            "log_dir": str(tmp_path / "logs"),
            "failed_links_file": str(tmp_path / "logs" / "failed_links.txt"),
        },
    }


@pytest.fixture
def config_file(sample_config, tmp_path):
    """Write sample_config to a real YAML file and return its path."""
    path = tmp_path / "config.yaml"
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(sample_config, fh)
    return str(path)


@pytest.fixture
def null_logger():
    """A logger that discards everything (for unit tests)."""
    log = logging.getLogger("test_unit")
    log.setLevel(logging.DEBUG)
    log.handlers.clear()
    log.addHandler(logging.NullHandler())
    return log
