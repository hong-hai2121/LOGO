# -*- coding: utf-8 -*-
"""
Script ghép video logo phông xanh vào video gốc
- Tự động tách phông xanh từ logo video gốc
- Lưu logo đã tách để dùng cho tất cả video
- GUI chọn vị trí logo
- Hỗ trợ GPU acceleration
"""

import os
import subprocess
import random
import cv2
import numpy as np
import tkinter as tk
from PIL import Image, ImageTk
import tempfile

# === CẤU HÌNH ===
INPUT_FOLDER = r"D:\Python\LOGO\VIDEOGOC"
LOGO_VIDEO_FOLDER = r"D:\Python\LOGO\logo video"  # Thư mục logo gốc (có phông xanh)
OUTPUT_FOLDER = r"D:\Python\LOGO\VIDEOLOGO"

# === CẤU HÌNH VIDEO INTRO (GHÉP VÀO CUỐI) ===
INTRO_VIDEO = r"D:\Python\LOGO\intro.mov"
INTRO_ENABLE = True

# === CẤU HÌNH CHROMA KEY ===
CHROMA_COLOR_HEX = "#08E8DE"
CHROMA_SIMILARITY = 0.3
CHROMA_BLEND = 0.1

# === CẤU HÌNH VIDEO OUTPUT ===
VIDEO_BITRATE = "6M"
VIDEO_QUALITY = 19

# === FORCE GPU TYPE ===
# Đặt = "nvidia" cho RTX/GTX, "amd" cho AMD, "intel" cho Intel, None = tự detect
FORCE_GPU_TYPE = "nvidia"  # RTX 4060 phải dùng nvidia


def hex_to_ffmpeg_color(hex_color):
    return "0x" + hex_color.lstrip('#')


def check_gpu_available():
    """Kiểm tra GPU encoder"""
    # Nếu force GPU type, dùng luôn không cần check
    if FORCE_GPU_TYPE:
        print(f"⚙️ Force GPU: {FORCE_GPU_TYPE}")
        return FORCE_GPU_TYPE
    
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True, timeout=10
        )
        encoders = result.stdout + result.stderr
        
        if "h264_nvenc" in encoders:
            test_cmd = [
                "ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "color=black:s=64x64:d=0.1",
                "-c:v", "h264_nvenc", "-f", "null", "-"
            ]
            if subprocess.run(test_cmd, capture_output=True, timeout=10).returncode == 0:
                return "nvidia"
        
        if "h264_amf" in encoders:
            return "amd"
        
        if "h264_qsv" in encoders:
            return "intel"
            
    except Exception as e:
        print(f"⚠️ Lỗi kiểm tra GPU: {e}")
    
    return None


def process_logo_remove_green_screen(input_path, output_path):
    """
    Tách phông xanh từ video logo, lưu WebM với alpha channel
    """
    chroma_color = hex_to_ffmpeg_color(CHROMA_COLOR_HEX)
    
    cmd = [
        "ffmpeg", "-y", "-hide_banner",
        "-i", input_path,
        "-filter_complex", f"format=rgba,colorkey={chroma_color}:{CHROMA_SIMILARITY}:{CHROMA_BLEND}",
        "-c:v", "libvpx-vp9",
        "-pix_fmt", "yuva420p",
        "-b:v", "2M",
        "-an",
        output_path
    ]
    
    print(f"   🔄 Đang tách phông xanh...")
    process = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
    
    if process.returncode != 0:
        print(f"   ❌ Lỗi: {process.stderr[-200:]}")
        return False
    
    return True


class LogoPositionSelector:
    """GUI để chọn vị trí logo"""
    
    def __init__(self, master, video_path, logo_path, scale=0.3):
        self.master = master
        self.master.title("Chọn vị trí logo video")
        self.scale = scale
        self.result = None
        
        self.video = cv2.VideoCapture(video_path)
        ret, frame = self.video.read()
        if not ret:
            raise RuntimeError("Không đọc được video")
        
        self.original_h, self.original_w = frame.shape[:2]
        self.frame = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
        self.frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
        self.display_h, self.display_w = self.frame.shape[:2]
        
        logo_cap = cv2.VideoCapture(logo_path)
        ret, logo_frame = logo_cap.read()
        if ret:
            self.logo_frame = logo_frame
            self.logo_h, self.logo_w = logo_frame.shape[:2]
        else:
            self.logo_frame = np.zeros((100, 100, 3), dtype=np.uint8)
            self.logo_h, self.logo_w = 100, 100
        logo_cap.release()
        
        self.canvas = tk.Canvas(master, width=self.display_w, height=self.display_h)
        self.canvas.pack()
        
        self.tk_frame = ImageTk.PhotoImage(Image.fromarray(self.frame))
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_frame)
        
        self.v_line = self.canvas.create_line(
            self.display_w // 2, 0, self.display_w // 2, self.display_h,
            fill="gray", dash=(4, 2)
        )
        self.h_line = self.canvas.create_line(
            0, self.display_h // 2, self.display_w, self.display_h // 2,
            fill="gray", dash=(4, 2)
        )
        
        self.logo_display_w = int(self.display_w * 0.25)
        self.logo_display_h = int(self.logo_display_w * self.logo_h / self.logo_w)
        self.logo_x = self.display_w - self.logo_display_w - 20
        self.logo_y = self.display_h - self.logo_display_h - 20
        
        self.rect = self.canvas.create_rectangle(
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_display_w, self.logo_y + self.logo_display_h,
            outline="red", width=2
        )
        
        self.update_logo_preview()
        
        self.canvas.bind("<B1-Motion>", self.move_logo)
        self.canvas.bind("<MouseWheel>", self.resize_logo)
        
        btn_frame = tk.Frame(master)
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="OK", command=self.save_and_exit, width=15).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Hủy", command=self.cancel, width=15).pack(side=tk.LEFT, padx=5)
        tk.Label(master, text="Kéo để di chuyển | Scroll để zoom").pack()
    
    def update_logo_preview(self):
        resized = cv2.resize(self.logo_frame, (self.logo_display_w, self.logo_display_h))
        resized = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        self.tk_logo = ImageTk.PhotoImage(Image.fromarray(resized))
        
        if hasattr(self, 'logo_image_id'):
            self.canvas.delete(self.logo_image_id)
        
        self.logo_image_id = self.canvas.create_image(
            self.logo_x, self.logo_y, anchor=tk.NW, image=self.tk_logo
        )
    
    def move_logo(self, event):
        self.logo_x = event.x
        self.logo_y = event.y
        
        self.canvas.coords(
            self.rect,
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_display_w, self.logo_y + self.logo_display_h
        )
        self.canvas.coords(self.logo_image_id, self.logo_x, self.logo_y)
        
        center_x, center_y = self.display_w // 2, self.display_h // 2
        logo_cx = self.logo_x + self.logo_display_w // 2
        logo_cy = self.logo_y + self.logo_display_h // 2
        self.canvas.itemconfig(self.v_line, fill="red" if abs(logo_cx - center_x) < 5 else "gray")
        self.canvas.itemconfig(self.h_line, fill="red" if abs(logo_cy - center_y) < 5 else "gray")
    
    def resize_logo(self, event):
        delta = 10 if event.delta > 0 else -10
        new_w = max(50, self.logo_display_w + delta)
        self.logo_display_w = new_w
        self.logo_display_h = int(new_w * self.logo_h / self.logo_w)
        
        self.canvas.coords(
            self.rect,
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_display_w, self.logo_y + self.logo_display_h
        )
        self.update_logo_preview()
    
    def save_and_exit(self):
        self.result = {
            "x": int(self.logo_x / self.scale),
            "y": int(self.logo_y / self.scale),
            "w": int(self.logo_display_w / self.scale),
        }
        self.video.release()
        self.master.quit()
        self.master.destroy()
    
    def cancel(self):
        self.result = None
        self.video.release()
        self.master.quit()
        self.master.destroy()


def select_logo_position(video_path, logo_path):
    root = tk.Tk()
    app = LogoPositionSelector(root, video_path, logo_path)
    root.mainloop()
    return app.result


def render_video(video_path, logo_path, output_path, position, gpu_type):
    """Ghép logo vào video - logo phải là webm có alpha channel"""
    pos_x, pos_y, logo_w = position["x"], position["y"], position["w"]
    
    filter_complex = (
        f"[1:v]scale={logo_w}:-1,format=rgba[logo];"
        f"[0:v][logo]overlay=x={pos_x}:y={pos_y}:shortest=1:format=auto[out]"
    )
    
    print(f"   📐 Position: ({pos_x}, {pos_y}), Width: {logo_w}")
    
    if gpu_type == "nvidia":
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-i", video_path, "-stream_loop", "-1", "-i", logo_path,
            "-filter_complex", filter_complex,
            "-map", "[out]", "-map", "0:a?",
            "-c:v", "h264_nvenc", "-preset", "p4",
            "-cq", str(VIDEO_QUALITY), "-b:v", VIDEO_BITRATE,
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-shortest", output_path
        ]
    elif gpu_type == "amd":
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-i", video_path, "-stream_loop", "-1", "-i", logo_path,
            "-filter_complex", filter_complex,
            "-map", "[out]", "-map", "0:a?",
            "-c:v", "h264_amf",
            "-b:v", VIDEO_BITRATE, "-maxrate", "8M", "-bufsize", "12M",
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-shortest", output_path
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-hide_banner",
            "-i", video_path, "-stream_loop", "-1", "-i", logo_path,
            "-filter_complex", filter_complex,
            "-map", "[out]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "fast", "-crf", str(VIDEO_QUALITY),
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-shortest", output_path
        ]
    
    print(f"   🎥 Rendering với {'GPU (' + gpu_type + ')' if gpu_type else 'CPU'}...")
    
    process = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        encoding='utf-8', errors='replace'
    )
    stdout, stderr = process.communicate()
    
    if process.returncode != 0:
        print(f"   ❌ GPU LỖI! Chi tiết:")
        print(f"   {'-'*50}")
        # In 500 ký tự cuối của stderr để thấy lỗi
        error_msg = stderr[-500:] if stderr else "Không có thông tin lỗi"
        for line in error_msg.split('\n'):
            if line.strip():
                print(f"   {line.strip()}")
        print(f"   {'-'*50}")
        raise Exception(f"GPU encoding thất bại. Xem lỗi ở trên để debug.")


def concatenate_intro(video_path, intro_path, output_path):
    """Ghép video intro vào cuối"""
    import shutil
    
    probe_cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", video_path
    ]
    result = subprocess.run(probe_cmd, capture_output=True, text=True)
    parts = result.stdout.strip().split(',')
    width, height = (int(parts[0]), int(parts[1])) if len(parts) >= 2 else (1920, 1080)
    
    temp_dir = tempfile.gettempdir()
    temp_main = os.path.join(temp_dir, "temp_main.mp4")
    temp_intro = os.path.join(temp_dir, "temp_intro.mp4")
    
    scale_filter = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-i", video_path,
        "-vf", scale_filter,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-pix_fmt", "yuv420p", temp_main
    ], capture_output=True)
    
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-i", intro_path,
        "-vf", scale_filter,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-pix_fmt", "yuv420p", temp_intro
    ], capture_output=True)
    
    list_file = os.path.join(temp_dir, "concat_list.txt")
    with open(list_file, "w", encoding="utf-8") as f:
        f.write(f"file '{temp_main}'\n")
        f.write(f"file '{temp_intro}'\n")
    
    process = subprocess.run([
        "ffmpeg", "-y", "-hide_banner",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c", "copy", "-movflags", "+faststart", output_path
    ], capture_output=True, encoding='utf-8', errors='replace')
    
    for f in [list_file, temp_main, temp_intro]:
        if os.path.exists(f):
            try: os.remove(f)
            except: pass
    
    if process.returncode != 0:
        shutil.copy(video_path, output_path)
        return False
    return True


def list_videos(folder, extensions=(".mp4", ".avi", ".mov", ".mkv")):
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(extensions)]


def main():
    print("="*60)
    print("🎬 GHÉP VIDEO LOGO PHÔNG XANH VÀO VIDEO GỐC")
    print("="*60)
    
    gpu_type = check_gpu_available()
    print(f"{'🚀 GPU: ' + gpu_type.upper() if gpu_type else '💻 CPU mode'}")
    
    print(f"\n📁 Video gốc: {INPUT_FOLDER}")
    print(f"📁 Logo video: {LOGO_VIDEO_FOLDER}")
    print(f"📁 Output: {OUTPUT_FOLDER}")
    print(f"🎨 Chroma: {CHROMA_COLOR_HEX}")
    print("="*60)
    
    if not os.path.isdir(INPUT_FOLDER):
        print(f"❌ Không tìm thấy: {INPUT_FOLDER}")
        return
    
    if not os.path.isdir(LOGO_VIDEO_FOLDER):
        print(f"❌ Không tìm thấy: {LOGO_VIDEO_FOLDER}")
        return
    
    videos = list_videos(INPUT_FOLDER)
    logo_videos = list_videos(LOGO_VIDEO_FOLDER)
    
    if not videos:
        print("❌ Không có video gốc")
        return
    
    if not logo_videos:
        print("❌ Không có video logo")
        return
    
    print(f"\n📹 {len(videos)} video gốc")
    print(f"🎬 {len(logo_videos)} video logo")
    
    # Chọn 1 logo video
    logo_original = random.choice(logo_videos)
    print(f"\n📌 Logo: {os.path.basename(logo_original)}")
    
    # GUI chọn vị trí
    position = select_logo_position(videos[0], logo_original)
    if not position:
        print("❌ Đã hủy")
        return
    
    print(f"✅ Vị trí: x={position['x']}, y={position['y']}, w={position['w']}")
    
    # Tách phông xanh và lưu vào temp
    temp_dir = tempfile.gettempdir()
    processed_logo = os.path.join(temp_dir, "processed_logo.webm")
    
    # === TẠM TẮT TÁCH PHÔNG XANH ĐỂ TEST GPU ===
    SKIP_CHROMA_KEY = False  # Đặt = False để bật lại tách phông xanh
    
    if SKIP_CHROMA_KEY:
        print(f"\n{'='*60}")
        print("⚠️ BƯỚC 1: BỎ QUA TÁCH PHÔNG XANH (TEST GPU)")
        print("="*60)
        processed_logo = logo_original  # Dùng logo gốc trực tiếp
        print(f"📹 Dùng logo gốc: {os.path.basename(logo_original)}")
    else:
        print(f"\n{'='*60}")
        print("🎨 BƯỚC 1: TÁCH PHÔNG XANH")
        print("="*60)
        print(f"📹 {os.path.basename(logo_original)}")
        
        if not process_logo_remove_green_screen(logo_original, processed_logo):
            print("❌ Không thể tách phông xanh")
            return
        
        size_mb = os.path.getsize(processed_logo) / (1024*1024)
        print(f"   ✅ OK ({size_mb:.1f} MB)")
    
    # Kiểm tra intro
    intro_enabled = INTRO_ENABLE and INTRO_VIDEO and os.path.exists(INTRO_VIDEO)
    if intro_enabled:
        print(f"🎬 Intro: {os.path.basename(INTRO_VIDEO)}")
    
    # Tạo output folder
    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    for f in os.listdir(OUTPUT_FOLDER):
        fp = os.path.join(OUTPUT_FOLDER, f)
        if os.path.isfile(fp):
            os.remove(fp)
    
    temp_folder = os.path.join(temp_dir, "logo_temp")
    if intro_enabled:
        os.makedirs(temp_folder, exist_ok=True)
    
    # Ghép video
    print(f"\n{'='*60}")
    print("🎥 BƯỚC 2: GHÉP VIDEO" + (" + INTRO" if intro_enabled else ""))
    print("="*60)
    
    success = 0
    for i, video_path in enumerate(videos, 1):
        print(f"\n[{i}/{len(videos)}] {os.path.basename(video_path)}")
        
        final_output = os.path.join(OUTPUT_FOLDER, os.path.basename(video_path))
        temp_output = os.path.join(temp_folder, os.path.basename(video_path)) if intro_enabled else final_output
        
        try:
            render_video(video_path, processed_logo, temp_output, position, gpu_type)
            print(f"   ✅ Logo OK")
            
            if intro_enabled:
                print(f"   🎬 Đang ghép intro...")
                if concatenate_intro(temp_output, INTRO_VIDEO, final_output):
                    print(f"   ✅ Intro OK")
                    if os.path.exists(temp_output):
                        os.remove(temp_output)
                else:
                    print(f"   ⚠️ Intro lỗi")
                    import shutil
                    shutil.move(temp_output, final_output)
            
            success += 1
        except Exception as e:
            print(f"   ❌ {e}")
    
    # Cleanup - CHỈ xóa file temp, KHÔNG xóa logo gốc
    # Chỉ xóa nếu processed_logo là file temp (nằm trong temp dir)
    if processed_logo != logo_original and os.path.exists(processed_logo):
        os.remove(processed_logo)
    if intro_enabled and os.path.exists(temp_folder):
        import shutil
        shutil.rmtree(temp_folder, ignore_errors=True)
    
    print(f"\n{'='*60}")
    print(f"✅ HOÀN TẤT! {success}/{len(videos)} video")
    print(f"📁 Output: {OUTPUT_FOLDER}")
    print("="*60)


if __name__ == "__main__":
    main()
