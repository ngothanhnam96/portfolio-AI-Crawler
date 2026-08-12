# Cốc Cốc Video Downloader

Tự động tải video từ danh sách link sử dụng **Cốc Cốc browser** và **yt-dlp**.

---

## Tính năng

- 📋 Đọc danh sách link từ `links.txt` (mỗi dòng 1 link)
- 🌐 Tự động mở từng URL bằng Cốc Cốc, kiểm tra trang phản hồi thành công
- 🔄 Tự động **Reload** nếu trang lỗi hoặc không phản hồi
- 📥 Tải video qua nút tải tích hợp của Cốc Cốc hoặc yt-dlp
- ✅ Xác nhận download **thực sự bắt đầu** (không chỉ `sleep()`)
- ↻ Retry tự động có giới hạn — link thất bại ghi vào `logs/failed_links.txt`
- 📝 Log trạng thái rõ ràng: `Đang xử lý / Thành công / Đang retry / Thất bại`
- ⚙️ Cấu hình linh hoạt qua `config.yaml` (timeout, retry, phương thức)
- 🖱️ File `run.bat` — người không biết code chỉ cần double-click

---

## Cấu trúc thư mục

```
portfolio-AI-Crawler/
├── main.py              # Điểm khởi chạy
├── config.yaml          # Cấu hình
├── links.txt            # Danh sách link cần tải
├── requirements.txt     # Thư viện Python
├── setup.bat            # Cài đặt lần đầu
├── run.bat              # Chạy tool
├── crawler/
│   ├── core.py          # Orchestrator chính
│   ├── browser.py       # Điều khiển Cốc Cốc qua Selenium
│   ├── downloader.py    # Quản lý tải (yt-dlp + Cốc Cốc)
│   └── logger_setup.py  # Cấu hình logging
├── assets/
│   └── capture_template.py  # Tiện ích chụp template nút tải
├── downloads/           # Video đã tải
└── logs/                # File log
```

---

## Cài đặt

### Yêu cầu
- **Python 3.10+** — https://www.python.org/downloads/  
- **Cốc Cốc Browser** — https://coccoc.com/  
- **ChromeDriver** tương thích với phiên bản Cốc Cốc (xem bên dưới)

### Bước 1 — Cài đặt thư viện

Double-click `setup.bat` hoặc chạy lệnh:

```bash
pip install -r requirements.txt
```

### Bước 2 — Cài đặt ChromeDriver

1. Mở Cốc Cốc → **Help > About CocCoc** → ghi nhớ phiên bản (ví dụ: `120.x.x`)
2. Tải ChromeDriver cùng phiên bản tại https://chromedriver.chromium.org/downloads
3. Đặt `chromedriver.exe` vào thư mục tool hoặc khai báo trong `config.yaml`:

```yaml
browser:
  driver_path: "C:/path/to/chromedriver.exe"
```

---

## Sử dụng

### 1. Thêm link vào `links.txt`

```
https://www.youtube.com/watch?v=...
https://www.facebook.com/watch?v=...
https://www.tiktok.com/@user/video/...
```

### 2. Chạy tool

**Cách đơn giản:** Double-click `run.bat`

**Dùng lệnh:**
```bash
python main.py
python main.py --method ytdlp        # ép dùng yt-dlp
python main.py --method coccoc       # ép dùng Cốc Cốc
python main.py --links my_links.txt  # dùng file link khác
```

Video được lưu tại thư mục `downloads/`.

---

## Cấu hình (`config.yaml`)

| Tham số | Mô tả | Mặc định |
|---------|-------|---------|
| `download.method` | `ytdlp` / `coccoc` / `auto` | `auto` |
| `download.max_retries` | Số lần retry khi thất bại | `3` |
| `download.retry_delay` | Giây chờ giữa các retry | `5` |
| `download.page_load_timeout` | Timeout tải trang (giây) | `30` |
| `download.video_detect_timeout` | Chờ video được phát hiện (giây) | `8` |
| `download.confirm_timeout` | Timeout xác nhận download bắt đầu (giây) | `25` |
| `download.download_timeout` | Timeout tổng thể mỗi video (giây) | `300` |
| `browser.coccoc_path` | Đường dẫn Cốc Cốc (trống = tự tìm) | `""` |
| `browser.driver_path` | Đường dẫn ChromeDriver (trống = tự tìm) | `""` |
| `browser.headless` | Chạy ẩn browser | `false` |

---

## Phương thức tải

| Phương thức | Mô tả |
|-------------|-------|
| `ytdlp` | Dùng yt-dlp — hỗ trợ 1000+ website, không cần mở browser |
| `coccoc` | Mở Cốc Cốc → chờ video → click nút tải tích hợp |
| `auto` *(mặc định)* | Thử `ytdlp` trước; nếu thất bại → dùng `coccoc` |

Phương thức `coccoc` dùng 3 chiến lược theo thứ tự:
1. Tìm element được inject vào DOM
2. Template matching với `assets/coccoc_download_btn.png`
3. Tọa độ xấp xỉ dựa trên vị trí cửa sổ browser

---

## Cải thiện độ chính xác nút Cốc Cốc

Chụp template nút tải để nhận diện chính xác hơn:

```bash
python assets/capture_template.py
```

Script hướng dẫn chụp và lưu `assets/coccoc_download_btn.png`.

---

## Xử lý sự cố

| Vấn đề | Giải pháp |
|--------|-----------|
| Không tìm thấy Cốc Cốc | Khai báo `browser.coccoc_path` trong config.yaml |
| ChromeDriver lỗi phiên bản | Tải đúng version tại chromedriver.chromium.org, khai báo `browser.driver_path` |
| Nút tải không được tìm thấy | Chạy `python assets/capture_template.py` để chụp template |
| Video không tải được với yt-dlp | Dùng `method: coccoc` hoặc cập nhật yt-dlp: `pip install -U yt-dlp` |

---

## Log

| File | Nội dung |
|------|----------|
| Console | Trạng thái thời gian thực |
| `logs/crawler_YYYYMMDD_HHMMSS.log` | Full log DEBUG |
| `logs/failed_links.txt` | Link thất bại (timestamp + lý do) |

