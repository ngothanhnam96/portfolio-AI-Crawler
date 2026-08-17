"""
Unit tests — crawler/logger_setup.py
"""
import logging
from pathlib import Path

import pytest

from crawler.logger_setup import setup_logger


class TestSetupLogger:
    def test_creates_log_directory(self, tmp_path):
        log_dir = str(tmp_path / "new_logs")
        assert not Path(log_dir).exists()
        setup_logger(log_dir)
        assert Path(log_dir).exists()

    def test_creates_timestamped_log_file(self, tmp_path):
        log_dir = str(tmp_path / "logs")
        setup_logger(log_dir)
        files = list(Path(log_dir).glob("crawler_*.log"))
        assert len(files) == 1

    def test_log_file_receives_messages(self, tmp_path):
        log_dir = str(tmp_path / "logs")
        logger = setup_logger(log_dir)
        logger.info("hello from test")
        log_file = next(Path(log_dir).glob("crawler_*.log"))
        assert "hello from test" in log_file.read_text(encoding="utf-8")

    def test_has_stream_and_file_handlers(self, tmp_path):
        log_dir = str(tmp_path / "logs")
        logger = setup_logger(log_dir)
        handler_types = {type(h) for h in logger.handlers}
        assert logging.StreamHandler in handler_types
        assert logging.FileHandler in handler_types

    def test_idempotent_no_duplicate_handlers(self, tmp_path):
        """Calling setup_logger twice must not double the handlers."""
        log_dir = str(tmp_path / "logs")
        logger = setup_logger(log_dir)
        count_first = len(logger.handlers)
        setup_logger(log_dir)               # second call
        assert len(logger.handlers) == count_first

    def test_file_handler_is_debug_level(self, tmp_path):
        log_dir = str(tmp_path / "logs")
        logger = setup_logger(log_dir)
        file_handler = next(h for h in logger.handlers if isinstance(h, logging.FileHandler))
        assert file_handler.level == logging.DEBUG

    def test_console_handler_is_info_level(self, tmp_path):
        log_dir = str(tmp_path / "logs")
        logger = setup_logger(log_dir)
        stream_handler = next(h for h in logger.handlers if type(h) is logging.StreamHandler)
        assert stream_handler.level == logging.INFO
