#!/usr/bin/env python3
"""
Cốc Cốc Video Downloader
Tự động tải video từ danh sách link sử dụng Cốc Cốc browser và yt-dlp
"""
import sys
import argparse
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tự động tải video từ danh sách link",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ví dụ sử dụng:
  python main.py
  python main.py --method ytdlp
  python main.py --links my_links.txt
  python main.py --config my_config.yaml
        """
    )
    parser.add_argument(
        "--config", "-c",
        default="config.yaml",
        metavar="FILE",
        help="Đường dẫn file cấu hình (mặc định: config.yaml)"
    )
    parser.add_argument(
        "--links", "-l",
        default=None,
        metavar="FILE",
        help="Đường dẫn file danh sách link (ghi đè config)"
    )
    parser.add_argument(
        "--method", "-m",
        choices=["ytdlp", "coccoc", "auto"],
        default=None,
        help="Phương thức tải: ytdlp | coccoc | auto (ghi đè config)"
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    try:
        from crawler.core import CrawlerApp

        app = CrawlerApp(config_path=args.config)

        # Ghi đè config từ CLI nếu có
        if args.links:
            app.config["paths"]["links_file"] = args.links
        if args.method:
            app.config["download"]["method"] = args.method

        app.run()

    except FileNotFoundError as e:
        print(f"\n[LỖI] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n[INFO] Đã dừng bởi người dùng (Ctrl+C)")
        sys.exit(0)
    except Exception as e:
        print(f"\n[LỖI] Lỗi không mong muốn: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
