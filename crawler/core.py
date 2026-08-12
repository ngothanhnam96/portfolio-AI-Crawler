"""
Core Orchestrator
Đọc danh sách link, điều phối retry logic, ghi log kết quả.
"""
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import List

import yaml

from .downloader import VideoDownloader
from .logger_setup import setup_logger


class CrawlerApp:
    """Ứng dụng chính: đọc links.txt và tải từng video."""

    def __init__(self, config_path: str = "config.yaml"):
        self.config = self._load_config(config_path)
        self.logger = setup_logger(self.config["paths"]["log_dir"])
        self._failed: List[str] = []

    # ── Cấu hình ─────────────────────────────────────────────────────────────

    def _load_config(self, path: str) -> dict:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(
                f"File cấu hình không tồn tại: {p.resolve()}\n"
                "Đảm bảo file config.yaml nằm cùng thư mục với main.py"
            )
        with open(p, encoding="utf-8") as fh:
            return yaml.safe_load(fh)

    # ── Đọc link ─────────────────────────────────────────────────────────────

    def read_links(self) -> List[str]:
        """Đọc và validate danh sách URL từ file links.txt."""
        links_file = Path(self.config["paths"]["links_file"])
        if not links_file.exists():
            self.logger.error(
                f"Không tìm thấy file link: {links_file.resolve()}\n"
                "  Tạo file links.txt và thêm link video (mỗi dòng 1 link)"
            )
            return []

        links: List[str] = []
        with open(links_file, encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, 1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith(("http://", "https://")):
                    links.append(line)
                else:
                    self.logger.warning(
                        f"  Dòng {lineno}: Bỏ qua (không phải URL hợp lệ): {line}"
                    )

        self.logger.info(f"Đọc được {len(links)} link từ '{links_file}'")
        return links

    # ── Vòng xử lý chính ─────────────────────────────────────────────────────

    def run(self) -> None:
        """Chạy toàn bộ quy trình: đọc link → tải → log kết quả."""
        links = self.read_links()
        if not links:
            self.logger.error("Không có link hợp lệ để xử lý. Dừng lại.")
            return

        downloader = VideoDownloader(self.config, self.logger)
        total = len(links)
        success_count = fail_count = 0

        self._print_header(total)

        try:
            for idx, link in enumerate(links, 1):
                result = self._process_one(idx, total, link, downloader)

                if result["success"]:
                    success_count += 1
                else:
                    fail_count += 1
                    self._failed.append(link)
                    self._append_failed_log(link, result.get("error", ""))

                # Nghỉ ngắn giữa các link để tránh rate-limit
                if idx < total:
                    time.sleep(1)
        finally:
            downloader.cleanup()

        self._print_summary(total, success_count, fail_count)

    def _process_one(
        self,
        idx: int,
        total: int,
        link: str,
        downloader: VideoDownloader,
    ) -> dict:
        """
        Xử lý một link với retry.
        Chỉ chuyển sang link tiếp theo khi đã xác nhận thành công
        hoặc đã hết số lần thử.
        """
        max_retries: int = self.config["download"]["max_retries"]
        retry_delay: int = self.config["download"]["retry_delay"]

        self.logger.info(f"\n{'─' * 52}")
        self.logger.info(f"[{idx}/{total}] {link}")
        self.logger.info(f"{'─' * 52}")

        last_result: dict = {}

        for attempt in range(1, max_retries + 1):
            status = f"Lần {attempt}/{max_retries}"

            if attempt == 1:
                self.logger.info(f"  ▶ Đang xử lý... ({status})")
            else:
                self.logger.info(f"  ↻ Đang retry... ({status})")
                time.sleep(retry_delay)

            last_result = downloader.download(link)

            if last_result["success"]:
                fname = last_result.get("filename", "file")
                meth = last_result.get("method", "")
                self.logger.info(f"  ✓ THÀNH CÔNG [{meth}]: {fname}")
                return last_result

            err = last_result.get("error", "Unknown error")
            self.logger.warning(f"  ✗ Thất bại ({status}): {err}")

        self.logger.error(
            f"  ✗ THẤT BẠI sau {max_retries} lần thử — link đã được ghi vào failed_links.txt"
        )
        return last_result or {"success": False, "error": "max retries exceeded"}

    # ── Ghi log thất bại ─────────────────────────────────────────────────────

    def _append_failed_log(self, link: str, error: str) -> None:
        failed_path = Path(self.config["paths"]["failed_links_file"])
        failed_path.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(failed_path, "a", encoding="utf-8") as fh:
            fh.write(f"{ts} | {link} | {error[:120]}\n")

    # ── In thông tin ─────────────────────────────────────────────────────────

    def _print_header(self, total: int) -> None:
        method = self.config["download"].get("method", "auto")
        dl_dir = Path(self.config["download"].get("download_dir", "downloads")).resolve()
        retries = self.config["download"]["max_retries"]

        self.logger.info("\n" + "═" * 52)
        self.logger.info("  CỐC CỐC VIDEO DOWNLOADER")
        self.logger.info("═" * 52)
        self.logger.info(f"  Tổng link   : {total}")
        self.logger.info(f"  Phương thức : {method}")
        self.logger.info(f"  Max retry   : {retries} lần")
        self.logger.info(f"  Thư mục tải : {dl_dir}")
        self.logger.info("═" * 52)

    def _print_summary(self, total: int, success: int, fail: int) -> None:
        self.logger.info("\n" + "═" * 52)
        self.logger.info("  KẾT QUẢ")
        self.logger.info("═" * 52)
        self.logger.info(f"  Tổng cộng  : {total}")
        self.logger.info(f"  Thành công : {success}  ✓")
        self.logger.info(f"  Thất bại   : {fail}  ✗")
        self.logger.info("═" * 52)

        if self._failed:
            failed_path = self.config["paths"]["failed_links_file"]
            self.logger.info(f"  Link thất bại → {failed_path}")
            self.logger.info("═" * 52)
