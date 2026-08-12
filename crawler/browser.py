"""
Cốc Cốc Browser Controller
Điều khiển Cốc Cốc browser qua Selenium để mở link và kích hoạt tải video.
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import List, Optional, Set

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


# ── Đường dẫn mặc định Cốc Cốc trên Windows ──────────────────────────────────
_COCCOC_PATHS = [
    r"C:\Program Files\CocCoc\Browser\Application\browser.exe",
    r"C:\Program Files (x86)\CocCoc\Browser\Application\browser.exe",
    r"C:\Users\{username}\AppData\Local\CocCoc\Browser\Application\browser.exe",
    r"C:\Users\{username}\AppData\Local\Programs\CocCoc\Browser\Application\browser.exe",
]

# Selector CSS có thể tìm thấy nút tải do Cốc Cốc inject vào trang
_DOM_DOWNLOAD_SELECTORS = [
    "[class*='coccoc-download']",
    "[id*='coccoc-download']",
    "[data-coccoc]",
    "button[title*='Tải']",
    "button[aria-label*='download' i]",
    "button[aria-label*='tải' i]",
]

# MIME type và đuôi file được coi là video
_VIDEO_MIMES = {"video/mp4", "video/webm", "video/x-flv", "video/avi",
                "application/x-mpegURL", "application/vnd.apple.mpegurl"}
_VIDEO_EXTS = {".mp4", ".webm", ".m3u8", ".flv", ".avi", ".mov", ".mkv", ".ts"}


class BrowserError(Exception):
    """Lỗi khởi động hoặc điều khiển browser"""


class CocCocBrowser:
    """
    Điều khiển Cốc Cốc thông qua Selenium ChromeDriver.

    Vòng đời:
        browser = CocCocBrowser(config, logger)
        browser.initialize()          # mở cửa sổ Cốc Cốc
        browser.navigate(url)         # điều hướng đến link
        browser.click_download_button()
        browser.close()               # đóng browser
    """

    def __init__(self, config: dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.driver: Optional[webdriver.Chrome] = None
        self._ready = False

    # ── Khởi tạo ──────────────────────────────────────────────────────────────

    def initialize(self) -> None:
        """Mở cửa sổ Cốc Cốc. Idempotent — gọi nhiều lần an toàn."""
        if self._ready:
            return

        options = self._build_chrome_options()
        service = self._build_service()

        try:
            self.driver = webdriver.Chrome(service=service, options=options)
            self.driver.set_page_load_timeout(
                self.config["download"].get("page_load_timeout", 30)
            )
            self._ready = True
            self.logger.info("Khởi động Cốc Cốc browser thành công")
        except WebDriverException as exc:
            raise BrowserError(
                f"Không thể khởi động Cốc Cốc: {exc}\n"
                "Kiểm tra:\n"
                "  1. Cốc Cốc đã được cài đặt chưa?\n"
                "  2. ChromeDriver có tương thích không? (cấu hình browser.driver_path)\n"
                "  3. Phiên bản Cốc Cốc: Help > About CocCoc"
            ) from exc

    def _find_coccoc_binary(self) -> str:
        configured = self.config["browser"].get("coccoc_path", "").strip()
        if configured and Path(configured).exists():
            return configured

        username = os.environ.get("USERNAME", os.environ.get("USER", ""))
        for template in _COCCOC_PATHS:
            candidate = Path(template.format(username=username))
            if candidate.exists():
                self.logger.debug(f"Tìm thấy Cốc Cốc: {candidate}")
                return str(candidate)

        raise BrowserError(
            "Không tìm thấy Cốc Cốc!\n"
            "  • Cài đặt tại https://coccoc.com/\n"
            "  • Hoặc cấu hình 'browser.coccoc_path' trong config.yaml"
        )

    def _build_chrome_options(self) -> ChromeOptions:
        options = ChromeOptions()
        options.binary_location = self._find_coccoc_binary()

        # Thư mục tải xuống
        dl_dir = str(Path(self.config["download"].get("download_dir", "downloads")).resolve())
        Path(dl_dir).mkdir(parents=True, exist_ok=True)

        options.add_experimental_option("prefs", {
            "download.default_directory": dl_dir,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True,
        })

        # Kích thước và vị trí cửa sổ
        w = self.config["browser"].get("window_width", 1280)
        h = self.config["browser"].get("window_height", 800)
        options.add_argument(f"--window-size={w},{h}")
        options.add_argument("--window-position=0,0")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--disable-extensions-except=")

        if self.config["browser"].get("headless", False):
            options.add_argument("--headless=new")

        # Bật performance logging để thu thập video URL qua CDP
        options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

        return options

    def _build_service(self) -> Service:
        # 1. Đường dẫn do người dùng chỉ định
        configured = self.config["browser"].get("driver_path", "").strip()
        if configured and Path(configured).exists():
            self.logger.debug(f"Dùng driver: {configured}")
            return Service(configured)

        # 2. Tìm chromedriver trong thư mục cài Cốc Cốc
        try:
            coccoc_dir = Path(self._find_coccoc_binary()).parent
            candidate = coccoc_dir / "chromedriver.exe"
            if candidate.exists():
                self.logger.debug(f"Dùng driver Cốc Cốc: {candidate}")
                return Service(str(candidate))
        except BrowserError:
            pass

        # 3. webdriver-manager (tải tự động)
        try:
            from webdriver_manager.chrome import ChromeDriverManager
            path = ChromeDriverManager().install()
            self.logger.debug(f"Driver từ webdriver-manager: {path}")
            return Service(path)
        except Exception as exc:
            self.logger.debug(f"webdriver-manager thất bại: {exc}")

        # 4. Tìm driver trong PATH
        return Service()

    # ── Điều hướng ───────────────────────────────────────────────────────────

    def navigate(self, url: str, max_reload: int = 2) -> bool:
        """
        Mở URL và đảm bảo trang phản hồi thành công.
        Tự động reload nếu trang lỗi, tối đa `max_reload` lần.

        Returns:
            True nếu trang tải thành công
        """
        if not self._ready:
            self.initialize()

        for attempt in range(max_reload + 1):
            try:
                if attempt == 0:
                    self.logger.debug(f"Mở URL: {url}")
                    self.driver.get(url)
                else:
                    self.logger.info(f"  Reload trang (lần {attempt}/{max_reload})...")
                    self.driver.refresh()

                # Chờ DOM sẵn sàng
                WebDriverWait(self.driver, 15).until(
                    lambda d: d.execute_script("return document.readyState")
                    in ("complete", "interactive")
                )

                if self._is_error_page():
                    self.logger.warning("  Trang phản hồi lỗi")
                    if attempt < max_reload:
                        time.sleep(3)
                        continue
                    return False

                self.logger.debug(f"  Trang tải xong: {self.driver.title[:60]!r}")
                return True

            except TimeoutException:
                self.logger.warning(f"  Timeout tải trang (lần {attempt + 1})")
            except WebDriverException as exc:
                self.logger.warning(
                    f"  Lỗi browser (lần {attempt + 1}): {str(exc).splitlines()[0]}"
                )

            if attempt < max_reload:
                time.sleep(3)

        return False

    def _is_error_page(self) -> bool:
        """Kiểm tra trang hiện tại có phải là trang lỗi không."""
        url = self.driver.current_url
        error_url_prefixes = ("chrome-error://", "about:blank")
        if any(url.startswith(p) for p in error_url_prefixes):
            return True

        try:
            src = self.driver.page_source
            error_strings = [
                "ERR_NAME_NOT_RESOLVED", "ERR_CONNECTION_REFUSED",
                "ERR_CONNECTION_TIMED_OUT", "ERR_INTERNET_DISCONNECTED",
                "This site can\u2019t be reached", "Không thể truy cập trang web này",
            ]
            return any(s in src for s in error_strings)
        except Exception:
            return False

    # ── Tải xuống ─────────────────────────────────────────────────────────────

    def click_download_button(self) -> bool:
        """
        Tìm và click nút tải xuống của Cốc Cốc.

        Thứ tự thử:
        1. DOM selector (nếu Cốc Cốc inject element vào trang)
        2. Template matching qua pyautogui (nếu có file assets/coccoc_download_btn.png)
        3. Tọa độ xấp xỉ dựa trên vị trí cửa sổ browser

        Returns:
            True nếu đã click được
        """
        # Phương pháp 1: DOM element
        if self._click_dom_button():
            self.logger.info("  Click DOM button thành công")
            return True

        # Phương pháp 2 & 3: PyAutoGUI
        return self._click_via_pyautogui()

    def _click_dom_button(self) -> bool:
        for selector in _DOM_DOWNLOAD_SELECTORS:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                visible = [e for e in elements if e.is_displayed()]
                if visible:
                    visible[0].click()
                    self.logger.debug(f"  DOM click: {selector}")
                    return True
            except Exception:
                continue
        return False

    def _click_via_pyautogui(self) -> bool:
        try:
            import pyautogui
        except ImportError:
            self.logger.warning("  pyautogui chưa cài đặt — bỏ qua click nút Cốc Cốc")
            return False

        # Lấy vị trí cửa sổ browser trên màn hình
        pos = self.driver.get_window_position()
        size = self.driver.get_window_size()
        win_x = pos.get("x", 0)
        win_y = pos.get("y", 0)
        win_w = size.get("width", 1280)

        # Thử template matching trước (chính xác hơn)
        template = Path("assets") / "coccoc_download_btn.png"
        if template.exists():
            try:
                location = pyautogui.locateCenterOnScreen(
                    str(template), confidence=0.7
                )
                if location:
                    btn_x, btn_y = location
                    self.logger.debug(f"  Template match: ({btn_x}, {btn_y})")
                    pyautogui.moveTo(btn_x, btn_y, duration=0.2)
                    time.sleep(0.2)
                    pyautogui.click(btn_x, btn_y)
                    return True
            except Exception as exc:
                self.logger.debug(f"  Template matching thất bại: {exc}")

        # Fallback: tọa độ xấp xỉ
        # Nút tải của Cốc Cốc nằm ở cạnh phải thanh địa chỉ (~130px từ rìa phải, ~75px từ trên)
        btn_x = win_x + win_w - 130
        btn_y = win_y + 75

        self.logger.debug(f"  Tọa độ xấp xỉ: ({btn_x}, {btn_y})")
        pyautogui.moveTo(btn_x, btn_y, duration=0.3)
        time.sleep(0.3)
        pyautogui.click(btn_x, btn_y)
        return True

    # ── CDP – thu thập video URL từ network log ───────────────────────────────

    def get_captured_video_urls(self) -> List[str]:
        """
        Phân tích performance log của Cốc Cốc để tìm URL video
        đã được trình duyệt tải (CDP Network.responseReceived).

        Returns:
            Danh sách URL video duy nhất (có thể rỗng)
        """
        try:
            logs = self.driver.get_log("performance")
        except Exception:
            return []

        seen: Set[str] = set()
        results: List[str] = []

        for entry in logs:
            try:
                msg = json.loads(entry["message"])["message"]
                if msg.get("method") != "Network.responseReceived":
                    continue
                resp = msg["params"]["response"]
                url: str = resp.get("url", "")
                mime: str = resp.get("mimeType", "")

                if url in seen:
                    continue
                if self._looks_like_video(url, mime):
                    seen.add(url)
                    results.append(url)
            except (KeyError, json.JSONDecodeError):
                continue

        return results

    @staticmethod
    def _looks_like_video(url: str, mime: str) -> bool:
        if any(m in mime for m in _VIDEO_MIMES):
            return True
        clean = url.lower().split("?")[0]
        return any(clean.endswith(ext) for ext in _VIDEO_EXTS)

    # ── Dọn dẹp ───────────────────────────────────────────────────────────────

    def close(self) -> None:
        """Đóng cửa sổ browser."""
        if self.driver and self._ready:
            try:
                self.driver.quit()
                self.logger.info("Đã đóng Cốc Cốc browser")
            except Exception:
                pass
            finally:
                self._ready = False
