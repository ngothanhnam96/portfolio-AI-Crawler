"""
Tiện ích chụp template nút tải xuống của Cốc Cốc

Mục đích:
  Chụp ảnh nút tải xuống xuất hiện trên thanh địa chỉ Cốc Cốc
  để dùng cho pyautogui template matching (nhận diện nút chính xác hơn).

Cách dùng:
  1. Mở Cốc Cốc và vào một trang có video (ví dụ: YouTube).
  2. Chờ nút tải xuống xuất hiện trên thanh địa chỉ Cốc Cốc.
  3. Chạy script này trong terminal:
       python assets/capture_template.py
  4. Nhập tọa độ 4 góc của nút tải khi được hỏi.
  5. File template sẽ được lưu tại assets/coccoc_download_btn.png
"""
import os
import sys
import time

# Thêm thư mục gốc vào sys.path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def main() -> None:
    try:
        import pyautogui
        from PIL import Image
    except ImportError:
        print("[LỖI] Cần cài đặt: pip install pyautogui Pillow")
        sys.exit(1)

    print("=" * 55)
    print("  CHỤP TEMPLATE NÚT TẢI XUỐNG CỐC CỐC")
    print("=" * 55)
    print()
    print("Hướng dẫn:")
    print("  1. Mở Cốc Cốc và vào trang có video (ví dụ YouTube)")
    print("  2. Chờ icon tải xuống xuất hiện trên thanh địa chỉ")
    print("  3. Nhấn Enter để chụp màn hình")
    print("  4. Nhập tọa độ 4 góc của nút tải")
    print()
    input("Nhấn Enter khi đã sẵn sàng... ")

    print("\nChụp màn hình sau 3 giây...")
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)

    screenshot = pyautogui.screenshot()
    screen_w, screen_h = screenshot.size
    print(f"\nĐã chụp: {screen_w}x{screen_h} px")
    print()
    print("Nhập tọa độ vùng nút tải xuống (tính bằng pixel):")
    print("  Mẹo: Dùng Snipping Tool (Win+Shift+S) để đo tọa độ.")
    print()

    try:
        x1 = int(input("  X góc trên-trái  : "))
        y1 = int(input("  Y góc trên-trái  : "))
        x2 = int(input("  X góc dưới-phải  : "))
        y2 = int(input("  Y góc dưới-phải  : "))
    except ValueError:
        print("[LỖI] Tọa độ không hợp lệ (nhập số nguyên).")
        sys.exit(1)

    # Kiểm tra vùng chọn
    if x1 >= x2 or y1 >= y2:
        print("[LỖI] Tọa độ không hợp lệ — x1 phải nhỏ hơn x2, y1 nhỏ hơn y2.")
        sys.exit(1)

    template = screenshot.crop((x1, y1, x2, y2))
    output_path = os.path.join(os.path.dirname(__file__), "coccoc_download_btn.png")
    template.save(output_path)

    print()
    print(f"[OK] Đã lưu template: {output_path}")
    print(f"     Kích thước: {template.size[0]}x{template.size[1]} px")
    print()
    print("Tool sẽ dùng file này để nhận diện nút tải tự động.")


if __name__ == "__main__":
    main()
