import cv2
import tkinter as tk
from PIL import Image, ImageTk, Image as PILImage
import os
import random
import subprocess
from moviepy.editor import (
    VideoFileClip,
    ImageClip,
    CompositeVideoClip,
    AudioFileClip,
    CompositeAudioClip
)
from moviepy.audio.fx.all import audio_loop

# === CẤU HÌNH TỰ ĐỘNG CẮT VIDEO ===
TRIM_ENABLE = True        # True = cắt video, False = giữ nguyên
TRIM_SECONDS = 4          # Số giây cần cắt ở cuối video

# === CẤU HÌNH NHẠC NỀN ===
BGM_ENABLE = True         # True = xử lý nhạc nền, False = giữ nguyên nhạc gốc
BGM_FOLDER = r"D:\Python\LOGO\BGM"   # Thư mục chứa file nhạc nền (.mp3, .wav, .m4a, .mp4, .mov, .mkv)
BGM_MODE = "replace"      # "mix" = trộn với tiếng gốc, "replace" = thay hoàn toàn tiếng gốc
BGM_VOLUME = 0.9          # Âm lượng nhạc nền (0.0 ~ 1.0)
VIDEO_VOLUME = 1.0        # Âm lượng tiếng gốc video khi BGM_MODE = "mix"


class LogoOverlayApp:
    def __init__(self, master, video_path, logo_path, scale=0.3):
        self.master = master
        self.master.title("Chọn vị trí logo")
        self.scale = scale
        self.logo_img = cv2.imread(logo_path, cv2.IMREAD_UNCHANGED)
        self.video = cv2.VideoCapture(video_path)

        ret, frame = self.video.read()
        if not ret:
            raise RuntimeError("Không đọc được frame đầu tiên của video.")
        self.original_frame = frame.copy()
        self.frame = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
        self.frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)

        self.canvas = tk.Canvas(master, width=self.frame.shape[1], height=self.frame.shape[0])
        self.canvas.pack()
        self.tk_frame = ImageTk.PhotoImage(Image.fromarray(self.frame))
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_frame)

        # Đường kẻ giữa màn hình (ngang + dọc)
        self.vertical_line = self.canvas.create_line(
            self.frame.shape[1] // 2, 0,
            self.frame.shape[1] // 2, self.frame.shape[0],
            fill="gray", dash=(4, 2)
        )

        self.horizontal_line = self.canvas.create_line(
            0, self.frame.shape[0] // 2,
            self.frame.shape[1], self.frame.shape[0] // 2,
            fill="gray", dash=(4, 2)
        )

        # Vị trí & kích thước logo (theo frame scale)
        self.logo_x = 50
        self.logo_y = 50
        self.logo_w = 100
        self.logo_h = 100

        # Rectangle khung viền logo
        self.rect = self.canvas.create_rectangle(
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_w,
            self.logo_y + self.logo_h,
            outline="red", width=2
        )

        # Hiển thị ảnh logo đè lên video
        self.tk_logo = self.get_resized_logo_image()
        self.logo_image_id = self.canvas.create_image(self.logo_x, self.logo_y, anchor=tk.NW, image=self.tk_logo)

        self.canvas.bind("<B1-Motion>", self.move_logo)
        self.canvas.bind("<MouseWheel>", self.resize_logo)

        tk.Button(master, text="OK", command=self.save_and_exit).pack()
        self.result = None

    def get_resized_logo_image(self):
        logo_rgba = cv2.cvtColor(self.logo_img, cv2.COLOR_BGRA2RGBA)
        pil_logo = PILImage.fromarray(logo_rgba).resize(
            (self.logo_w, self.logo_h), resample=PILImage.Resampling.LANCZOS
        )
        return ImageTk.PhotoImage(pil_logo)

    def move_logo(self, event):
        center_x = self.frame.shape[1] // 2
        center_y = self.frame.shape[0] // 2

        self.logo_x = event.x
        self.logo_y = event.y

        logo_center_x = self.logo_x + self.logo_w // 2
        logo_center_y = self.logo_y + self.logo_h // 2

        self.canvas.itemconfig(
            self.vertical_line,
            fill="red" if logo_center_x == center_x else "gray"
        )
        self.canvas.itemconfig(
            self.horizontal_line,
            fill="red" if logo_center_y == center_y else "gray"
        )

        self.redraw()

    def resize_logo(self, event):
        delta = 10 if event.delta > 0 else -10
        self.logo_w = max(20, self.logo_w + delta)
        self.logo_h = max(20, self.logo_h + delta)
        self.redraw()

    def redraw(self):
        self.canvas.coords(
            self.rect,
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_w,
            self.logo_y + self.logo_h
        )
        self.tk_logo = self.get_resized_logo_image()
        self.canvas.itemconfig(self.logo_image_id, image=self.tk_logo)
        self.canvas.coords(self.logo_image_id, self.logo_x, self.logo_y)

    def save_and_exit(self):
        # Lưu theo tỉ lệ phần trăm so với frame đang hiển thị
        self.result = {
            "x_pct": self.logo_x / self.frame.shape[1],
            "y_pct": self.logo_y / self.frame.shape[0],
            "w_pct": self.logo_w / self.frame.shape[1],
            "h_pct": self.logo_h / self.frame.shape[0],
        }
        self.master.quit()
        self.master.destroy()


def pick_gpu_codec():
    try:
        out = subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True, stderr=subprocess.STDOUT)
    except Exception:
        return None
    for c in ["h264_nvenc", "hevc_nvenc", "h264_amf", "hevc_amf", "h264_qsv", "hevc_qsv"]:
        if c in out:
            return c
    return None


GPU_CODEC = pick_gpu_codec()  # VD trả về 'h264_nvenc' nếu có


def render_video_with_logo(video_path, logo_path, result, output_path, mode="fit", bgm_path=None):
    video = VideoFileClip(video_path, audio=True)

    # ✂️ Cắt video nếu được bật và đủ dài
    if TRIM_ENABLE and video.duration > TRIM_SECONDS:
        print(f"✂️ Cắt bỏ {TRIM_SECONDS}s cuối khỏi video {os.path.basename(video_path)}")
        video = video.subclip(0, video.duration - TRIM_SECONDS)
    elif TRIM_ENABLE:
        print(f"⚠️ Video {os.path.basename(video_path)} ngắn hơn {TRIM_SECONDS}s, không cắt.")

    vw, vh = video.size
    x = result["x_pct"] * vw
    y = result["y_pct"] * vh
    w_box = result["w_pct"] * vw
    h_box = result["h_pct"] * vh

    lw, lh = PILImage.open(logo_path).size
    aspect_logo = lw / lh
    aspect_box = w_box / h_box

    if mode == "fit":
        # Logo nằm gọn trong box (không tràn ra)
        if aspect_logo > aspect_box:
            nw = w_box
            nh = w_box / aspect_logo
        else:
            nh = h_box
            nw = h_box * aspect_logo
        ox = x + (w_box - nw) / 2
        oy = y + (h_box - nh) / 2
    else:
        # Logo có thể tràn ra ngoài box
        if aspect_logo > aspect_box:
            nh = h_box
            nw = h_box * aspect_logo
        else:
            nw = w_box
            nh = w_box / aspect_logo
        ox = x - (nw - w_box) / 2
        oy = y - (nh - h_box) / 2

    # Quan trọng: bỏ audio khỏi clip hình ảnh để tránh dính audio gốc vào CompositeVideoClip
    video_visual = video.without_audio()

    logo = (
        ImageClip(logo_path)
        .resize(newsize=(int(nw), int(nh)))
        .set_position((ox, oy))
        .set_duration(video.duration)
    )

    final = CompositeVideoClip([video_visual, logo], size=(vw, vh))

    # ===== XỬ LÝ AUDIO (BGM_ENABLE quyết định) =====
    if BGM_ENABLE:
        # Chuẩn hoá mode (phòng bị viết hoa/thường lẫn lộn)
        mode_norm = (BGM_MODE or "").strip().lower()

        if bgm_path is not None:
            try:
                ext = os.path.splitext(bgm_path)[1].lower()
                video_exts = [".mp4", ".mov", ".mkv", ".avi"]

                # Nếu BGM là video (mp4, mov, mkv...), lấy audio track ra
                if ext in video_exts:
                    print(f"🎧 Lấy audio từ file video BGM: {os.path.basename(bgm_path)}")
                    bgm_video_clip = VideoFileClip(bgm_path)
                    bgm = bgm_video_clip.audio
                else:
                    # Nếu là file audio (mp3, wav, m4a...)
                    bgm = AudioFileClip(bgm_path)

                # Lặp nhạc cho đủ chiều dài video hoặc cắt bớt
                if bgm.duration < video.duration:
                    bgm = audio_loop(bgm, duration=video.duration)
                else:
                    bgm = bgm.subclip(0, video.duration)

                # Chỉnh âm lượng nhạc nền
                bgm = bgm.volumex(BGM_VOLUME)

                if mode_norm == "replace":
                    # THAY HOÀN TOÀN: chỉ còn nhạc nền, không bao giờ dùng lại audio gốc
                    final = final.set_audio(bgm)

                else:
                    # "mix" – trộn với tiếng gốc
                    if video.audio is not None:
                        original_audio = video.audio.volumex(VIDEO_VOLUME)
                        mixed_audio = CompositeAudioClip([original_audio, bgm])
                        final = final.set_audio(mixed_audio)
                    else:
                        # Video không có tiếng gốc, chỉ dùng nhạc nền
                        final = final.set_audio(bgm)

            except Exception as e:
                print(f"⚠️ Lỗi khi xử lý nhạc nền ({e}), dùng lại audio gốc nếu có...")
                if video.audio is not None:
                    final = final.set_audio(video.audio)
        else:
            # BGM_ENABLE = True nhưng không có file nhạc -> giữ nguyên audio gốc nếu có
            if video.audio is not None:
                final = final.set_audio(video.audio)
    else:
        # BGM_ENABLE = False -> giữ nguyên nhạc/nội dung audio cũ của video
        if video.audio is not None:
            final = final.set_audio(video.audio)

    # ===== GPU / CPU render an toàn =====
    codec = GPU_CODEC if GPU_CODEC else "libx264"
    ff_args = []
    if "nvenc" in (codec or ""):
        ff_args = [
            "-preset", "p5",
            "-rc", "vbr",
            "-cq", "19",
            "-b:v", "6M",
            "-maxrate", "8M",
            "-bufsize", "12M"
        ]
    elif codec in ("h264_qsv", "h264_amf"):
        ff_args = ["-b:v", "6M", "-maxrate", "8M", "-bufsize", "12M"]

    try:
        final.write_videofile(
            output_path,
            codec=codec,
            audio_codec="aac",
            ffmpeg_params=ff_args + [
                "-pix_fmt", "yuv420p",     # màu chuẩn
                "-profile:v", "high",      # tránh loè màu
                "-movflags", "+faststart"  # hỗ trợ phát sớm
            ]
        )
    except Exception as e:
        print(f"⚠️ GPU render lỗi ({e}), fallback sang CPU (libx264)...")
        final.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            ffmpeg_params=[
                "-pix_fmt", "yuv420p",
                "-profile:v", "high",
                "-movflags", "+faststart"
            ]
        )


def list_videos_in_folder(folder_path, extensions=(".mp4", ".avi", ".mov", ".mkv")):
    return [
        os.path.join(folder_path, f)
        for f in os.listdir(folder_path)
        if f.lower().endswith(extensions)
    ]


def get_random_logo_from_folder(logo_folder, extensions=(".png", ".jpg", ".jpeg")):
    logos = [f for f in os.listdir(logo_folder) if f.lower().endswith(extensions)]
    if not logos:
        raise FileNotFoundError("❌ Không tìm thấy logo nào trong thư mục.")
    return os.path.join(logo_folder, random.choice(logos))


def get_random_bgm_from_folder(
    bgm_folder,
    extensions=(".mp3", ".wav", ".m4a", ".mp4", ".mov", ".mkv")
):
    if not os.path.isdir(bgm_folder):
        raise FileNotFoundError(f"❌ Thư mục nhạc nền không tồn tại: {bgm_folder}")
    tracks = [
        os.path.join(bgm_folder, f)
        for f in os.listdir(bgm_folder)
        if f.lower().endswith(extensions)
    ]
    if not tracks:
        raise FileNotFoundError("❌ Không tìm thấy file nhạc nền nào trong thư mục.")
    return random.choice(tracks)


def run_logo_overlay_selector(video_path, logo_path):
    root = tk.Tk()
    app = LogoOverlayApp(root, video_path, logo_path)
    root.mainloop()
    return app.result


def main():
    input_folder = r"D:\Python\LOGO\VIDEOGOC"
    output_folder = r"D:\Python\LOGO\VIDEOLOGO"
    logo_folder = r"D:\Python\LOGO\logo"

    if not os.path.isdir(input_folder):
        print("❌ Thư mục VIDEO GỐC không tồn tại.")
        return

    videos = list_videos_in_folder(input_folder)
    if not videos:
        print("❌ Không tìm thấy video nào trong thư mục.")
        return

    print(f"⚙️ Trim Mode: {'BẬT' if TRIM_ENABLE else 'TẮT'} ({TRIM_SECONDS}s nếu bật)")
    print(f"🎵 BGM Mode: {'BẬT' if BGM_ENABLE else 'TẮT'} - {BGM_MODE}\n")

    # Chọn 1 logo và 1 video để lấy vị trí logo
    logo_path_for_position = get_random_logo_from_folder(logo_folder)
    print(f"🎯 Chọn vị trí logo từ video đầu tiên với logo: {os.path.basename(logo_path_for_position)}")
    result = run_logo_overlay_selector(videos[0], logo_path_for_position)
    if not result:
        print("❌ Bạn chưa chọn vị trí logo.")
        return

    # Tạo thư mục output và xoá file cũ
    os.makedirs(output_folder, exist_ok=True)
    for file in os.listdir(output_folder):
        file_path = os.path.join(output_folder, file)
        if os.path.isfile(file_path):
            os.remove(file_path)
    print("🧹 Đã xóa toàn bộ video cũ trong VIDEOLOGO")

    # Xử lý từng video
    for video_path in videos:
        logo_path = get_random_logo_from_folder(logo_folder)

        # Nếu dùng nhạc nền thì chọn một track random
        bgm_path = None
        if BGM_ENABLE:
            try:
                bgm_path = get_random_bgm_from_folder(BGM_FOLDER)
                print(f"🎵 Nhạc nền: {os.path.basename(bgm_path)}")
            except Exception as e:
                print(f"⚠️ Lỗi nhạc nền: {e}. Sẽ dùng audio gốc.")

        filename = os.path.basename(video_path)
        output_path = os.path.join(output_folder, filename)
        print(f"🛠 Đang xử lý: {filename} với logo {os.path.basename(logo_path)}")
        render_video_with_logo(video_path, logo_path, result, output_path, bgm_path=bgm_path)

    print("\n✅ Hoàn tất! Toàn bộ video đã được xuất ra:", output_folder)


if __name__ == "__main__":
    main()
