"""
Video Downloader
Điều phối tải video qua yt-dlp và/hoặc Cốc Cốc browser.
"""
import logging
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Set

from .browser import BrowserError, CocCocBrowser


@dataclass
class DownloadResult:
    """Kết quả của một lần tải video."""
    success: bool
    filename: str = ""
    method: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "filename": self.filename,
            "method": self.method,
            "error": self.error,
        }


class VideoDownloader:
    """
    Điều phối tải video theo phương thức được cấu hình:
      - ytdlp  : dùng yt-dlp CLI
      - coccoc : mở Cốc Cốc, click nút tải
      - auto   : thử yt-dlp trước, fallback sang coccoc
    """

    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.download_dir = self._init_download_dir()
        self._browser: Optional[CocCocBrowser] = None
        self._ytdlp_ok = self._check_ytdlp()

    # ── Khởi tạo ──────────────────────────────────────────────────────────────

    def _init_download_dir(self) -> Path:
        path = Path(self.config["download"].get("download_dir", "downloads"))
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _check_ytdlp(self) -> bool:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "yt_dlp", "--version"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                self.logger.debug(f"yt-dlp {result.stdout.strip()} (via {sys.executable})")
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass

        self.logger.warning(
            "yt-dlp không tìm thấy trong môi trường Python hiện tại — phương thức 'ytdlp' không khả dụng.\n"
            "  Cài đặt: pip install yt-dlp"
        )
        return False

    def _get_browser(self) -> CocCocBrowser:
        if self._browser is None:
            self._browser = CocCocBrowser(self.config, self.logger)
        return self._browser

    # ── API công khai ─────────────────────────────────────────────────────────

    def download(self, url: str) -> dict:
        """
        Tải video từ URL với phương thức được cấu hình.

        Returns:
            dict: { success, filename, method, error }
        """
        method = self.config["download"].get("method", "auto")

        if method == "ytdlp":
            return self._download_ytdlp(url).to_dict()

        if method == "coccoc":
            return self._download_coccoc(url).to_dict()

        # method == "auto":
        # Bước 0: URL là file video trực tiếp (.mp4, .webm, ...) → tải thẳng bằng requests
        if self._is_direct_video_url(url):
            result = self._download_direct(url)
            if result.success:
                return result.to_dict()

        # Bước 1: yt-dlp (hỗ trợ YouTube, Facebook, TikTok, ...)
        if self._ytdlp_ok:
            result = self._download_ytdlp(url)
            if result.success:
                return result.to_dict()
            self.logger.info("  yt-dlp thất bại → thử Cốc Cốc...")

        # Bước 2: Cốc Cốc browser
        return self._download_coccoc(url).to_dict()

    @staticmethod
    def _is_direct_video_url(url: str) -> bool:
        """True nếu URL trỏ thẳng đến file video (không cần extractor)."""
        VIDEO_EXTS = {'.mp4', '.webm', '.m3u8', '.flv', '.avi', '.mov', '.mkv', '.ts', '.ogv'}
        clean = url.split('?')[0].lower()
        return any(clean.endswith(ext) for ext in VIDEO_EXTS)

    # ── yt-dlp ────────────────────────────────────────────────────────────────

    def _download_ytdlp(self, url: str) -> DownloadResult:
        if not self._ytdlp_ok:
            return DownloadResult(False, method="ytdlp",
                                  error="yt-dlp không khả dụng")

        self.logger.info("  [yt-dlp] Đang tải...")
        before = self._snapshot_dir()
        output_tmpl = str(self.download_dir / "%(title)s.%(ext)s")

        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--js-runtimes", "node",   # Node.js runtime for YouTube JS decryption
            "--no-playlist",
            "--output", output_tmpl,
            "--no-warnings",
            "--newline",
            url,
        ]

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert proc.stdout is not None

            last_lines: List[str] = []
            for raw in proc.stdout:
                line = raw.rstrip()
                if not line:
                    continue
                last_lines.append(line)
                if len(last_lines) > 20:
                    last_lines.pop(0)
                # Hiển thị tiến trình tải
                if any(tag in line for tag in ("[download]", "[info]", "[hlsnative]")):
                    self.logger.info(f"    {line}")

            proc.wait(timeout=self.config["download"].get("download_timeout", 300))

            if proc.returncode == 0:
                after = self._snapshot_dir()
                new = [f for f in after - before if not f.endswith((".part", ".ytdl"))]
                filename = new[0] if new else "file đã tải"
                return DownloadResult(True, filename=filename, method="ytdlp")

            # Lấy dòng lỗi cuối
            error_line = next(
                (l for l in reversed(last_lines) if "ERROR" in l.upper() or l.strip()),
                "yt-dlp thất bại"
            )
            return DownloadResult(False, method="ytdlp", error=error_line[:200])

        except subprocess.TimeoutExpired:
            proc.kill()
            return DownloadResult(False, method="ytdlp",
                                  error="Quá thời gian chờ (timeout)")
        except Exception as exc:
            return DownloadResult(False, method="ytdlp", error=str(exc)[:200])

    # ── Cốc Cốc ───────────────────────────────────────────────────────────────

    def _download_coccoc(self, url: str) -> DownloadResult:
        self.logger.info("  [Cốc Cốc] Khởi động browser...")
        try:
            browser = self._get_browser()
            browser.initialize()
        except BrowserError as exc:
            return DownloadResult(False, method="coccoc", error=str(exc))

        # Mở trang
        self.logger.info("  [Cốc Cốc] Đang tải trang...")
        if not browser.navigate(url):
            return DownloadResult(False, method="coccoc",
                                  error="Không thể tải trang (kiểm tra URL hoặc kết nối mạng)")

        # Chờ video được phát hiện & network traffic ổn định
        detect_sec = self.config["download"].get("video_detect_timeout", 8)
        self.logger.info(f"  [Cốc Cốc] Chờ video được phát hiện ({detect_sec}s)...")
        time.sleep(detect_sec)

        # Thử lấy video URL từ CDP network log để tải trực tiếp
        video_urls = browser.get_captured_video_urls()
        if video_urls:
            self.logger.info(
                f"  [Cốc Cốc] Phát hiện {len(video_urls)} video URL qua CDP"
            )
            for vurl in video_urls:
                res = self._download_direct(vurl, referrer=url)
                if res.success:
                    return res
            self.logger.info("  [Cốc Cốc] Tải trực tiếp thất bại → thử nút Cốc Cốc")

        # Click nút tải của Cốc Cốc
        self.logger.info("  [Cốc Cốc] Tìm và click nút tải xuống...")
        before = self._snapshot_dir()

        if not browser.click_download_button():
            return DownloadResult(
                False, method="coccoc",
                error=(
                    "Không tìm thấy nút tải xuống.\n"
                    "  Gợi ý: Chụp template assets/coccoc_download_btn.png\n"
                    "  (chạy python assets/capture_template.py)"
                )
            )

        # Xác nhận download thực sự bắt đầu (không chỉ sleep)
        confirm_sec = self.config["download"].get("confirm_timeout", 25)
        self.logger.info(
            f"  [Cốc Cốc] Xác nhận download bắt đầu (tối đa {confirm_sec}s)..."
        )
        return self._wait_for_new_file(before, confirm_sec, "coccoc")

    def _download_direct(self, video_url: str, referrer: str = "") -> DownloadResult:
        """Tải file video qua HTTP requests từ URL đã biết."""
        try:
            import requests

            url_path = video_url.split("?")[0].rstrip("/").split("/")[-1]
            if not url_path or "." not in url_path:
                url_path = "video.mp4"

            save_path = self.download_dir / url_path
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                "Referer": referrer,
            }

            resp = requests.get(video_url, headers=headers,
                                stream=True, timeout=30)
            resp.raise_for_status()

            downloaded = 0
            with open(save_path, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
                        downloaded += len(chunk)

            if downloaded > 0:
                return DownloadResult(True, filename=save_path.name, method="direct")

            if save_path.exists():
                save_path.unlink()
            return DownloadResult(False, method="direct", error="File rỗng")

        except Exception as exc:
            return DownloadResult(False, method="direct", error=str(exc)[:200])

    # ── Theo dõi thư mục tải ─────────────────────────────────────────────────

    def _wait_for_new_file(
        self, before: Set[str], timeout: int, method: str
    ) -> DownloadResult:
        """
        Chờ file mới xuất hiện trong thư mục download.
        Phát hiện cả file .crdownload (Chrome đang tải) và file hoàn thành.
        Không dùng sleep cố định — kiểm tra thực tế sau mỗi giây.
        """
        deadline = time.time() + timeout

        while time.time() < deadline:
            after = self._snapshot_dir()
            new = after - before

            if new:
                completed = [f for f in new
                             if not f.endswith((".crdownload", ".part", ".tmp"))]
                in_progress = [f for f in new if f.endswith(".crdownload")]

                if completed:
                    return DownloadResult(True, filename=completed[0], method=method)
                if in_progress:
                    self.logger.info(
                        f"  Download đang tiến hành: {in_progress[0]}"
                    )
                    return DownloadResult(True, filename=in_progress[0], method=method)

            time.sleep(1)

        return DownloadResult(
            False, method=method,
            error=f"Download không bắt đầu sau {timeout} giây"
        )

    def _snapshot_dir(self) -> Set[str]:
        """Trả về tập tên file hiện có trong thư mục download."""
        try:
            return {f.name for f in self.download_dir.iterdir() if f.is_file()}
        except Exception:
            return set()

    # ── Dọn dẹp ──────────────────────────────────────────────────────────────

    def cleanup(self) -> None:
        """Giải phóng tài nguyên (đóng browser nếu đang mở)."""
        if self._browser:
            self._browser.close()
            self._browser = None
