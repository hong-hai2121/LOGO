# -*- coding: utf-8 -*-
"""
Script tách phông xanh từ video logo và lưu cache
- Chạy 1 lần để tạo cache
- Sau đó dùng VideoLogoGreenScreen.py để ghép
"""

import os
import subprocess

# === CẤU HÌNH ===
LOGO_VIDEO_FOLDER = r"D:\Python\LOGO\logo video"  # Thư mục chứa video logo gốc
CACHE_FOLDER = r"D:\Python\LOGO\logo_cache"  # Thư mục lưu video đã tách nền

# Màu phông xanh cần tách
CHROMA_COLOR_HEX = "#08E8DE"

# Cấu hình chroma key
CHROMA_SIMILARITY = 0.3  # 0.0-1.0, cao hơn = bắt nhiều màu hơn
CHROMA_BLEND = 0.1  # Độ mờ viền


def hex_to_ffmpeg_color(hex_color):
    return "0x" + hex_color.lstrip('#')


def remove_green_screen_and_save(input_path, output_path):
    """
    Tách phông xanh từ video và lưu dạng WebM với alpha channel
    """
    chroma_color = hex_to_ffmpeg_color(CHROMA_COLOR_HEX)
    
    cmd = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", input_path,
        "-filter_complex", f"format=rgba,colorkey={chroma_color}:{CHROMA_SIMILARITY}:{CHROMA_BLEND}",
        "-c:v", "libvpx-vp9",
        "-pix_fmt", "yuva420p",
        "-b:v", "2M",
        "-an",  # Bỏ audio
        output_path
    ]
    
    print(f"   🔄 Đang xử lý...")
    
    process = subprocess.run(
        cmd,
        capture_output=True,
        encoding='utf-8',
        errors='replace'
    )
    
    if process.returncode != 0:
        print(f"   ❌ Lỗi: {process.stderr[-300:]}")
        return False
    
    return True


def list_videos(folder, extensions=(".mp4", ".avi", ".mov", ".mkv")):
    if not os.path.isdir(folder):
        return []
    return [
        os.path.join(folder, f)
        for f in os.listdir(folder)
        if f.lower().endswith(extensions)
    ]


def main():
    print("="*60)
    print("🎨 TÁCH PHÔNG XANH VIDEO LOGO")
    print("="*60)
    print(f"📁 Input: {LOGO_VIDEO_FOLDER}")
    print(f"📁 Output: {CACHE_FOLDER}")
    print(f"🎨 Màu: {CHROMA_COLOR_HEX}")
    print(f"📐 Similarity: {CHROMA_SIMILARITY}, Blend: {CHROMA_BLEND}")
    print("="*60)
    
    # Kiểm tra thư mục input
    if not os.path.isdir(LOGO_VIDEO_FOLDER):
        print(f"❌ Không tìm thấy: {LOGO_VIDEO_FOLDER}")
        return
    
    # Tạo thư mục output
    os.makedirs(CACHE_FOLDER, exist_ok=True)
    
    # Lấy danh sách video
    videos = list_videos(LOGO_VIDEO_FOLDER)
    if not videos:
        print("❌ Không có video logo nào")
        return
    
    print(f"\n📹 Tìm thấy {len(videos)} video logo")
    
    # Xử lý từng video
    success = 0
    for i, video_path in enumerate(videos, 1):
        basename = os.path.splitext(os.path.basename(video_path))[0]
        output_path = os.path.join(CACHE_FOLDER, f"{basename}.webm")
        
        print(f"\n[{i}/{len(videos)}] {os.path.basename(video_path)}")
        
        # Kiểm tra đã có cache chưa
        if os.path.exists(output_path):
            print(f"   ⏭️ Đã có cache, bỏ qua")
            success += 1
            continue
        
        if remove_green_screen_and_save(video_path, output_path):
            size_mb = os.path.getsize(output_path) / (1024*1024)
            print(f"   ✅ OK ({size_mb:.1f} MB)")
            success += 1
        else:
            print(f"   ❌ Thất bại")
    
    print(f"\n{'='*60}")
    print(f"✅ HOÀN TẤT! {success}/{len(videos)} video")
    print(f"📁 Cache: {CACHE_FOLDER}")
    print("="*60)
    print("\n💡 Bây giờ chạy VideoLogoGreenScreen.py để ghép video!")


if __name__ == "__main__":
    main()
