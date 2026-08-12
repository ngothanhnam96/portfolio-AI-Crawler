"""
Logger Setup
Cấu hình logging ra console (có màu status) và file
"""
import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logger(log_dir: str = "logs") -> logging.Logger:
    """
    Tạo logger ghi ra cả console (INFO) và file (DEBUG).

    Args:
        log_dir: Thư mục lưu file log

    Returns:
        logging.Logger đã được cấu hình
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = Path(log_dir) / f"crawler_{timestamp}.log"

    logger = logging.getLogger("coccoc_crawler")
    logger.setLevel(logging.DEBUG)

    # Tránh thêm handler trùng nếu gọi nhiều lần
    if logger.handlers:
        return logger

    # ── Console handler (INFO) ─────────────────────────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(
        fmt="[%(asctime)s] %(message)s",
        datefmt="%H:%M:%S"
    ))

    # ── File handler (DEBUG) ───────────────────────────────
    file_h = logging.FileHandler(log_file, encoding="utf-8")
    file_h.setLevel(logging.DEBUG)
    file_h.setFormatter(logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)-8s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

    logger.addHandler(console)
    logger.addHandler(file_h)

    logger.info(f"Log file: {log_file.resolve()}")
    return logger
