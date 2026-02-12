import cv2
import tkinter as tk
from PIL import Image, ImageTk, Image as PILImage
import os
import random
import subprocess
import whisper
import torch
from moviepy.editor import (
    VideoFileClip,
    ImageClip,
    CompositeVideoClip,
    AudioFileClip,
    CompositeAudioClip,
    concatenate_videoclips
)
from moviepy.audio.fx.all import audio_loop

# === CẤU HÌNH TỰ ĐỘNG PHÁT HIỆN "FOLLOW" ===
AUTO_DETECT_FOLLOW = True      # True = tự động phát hiện và cắt, False = tắt
FOLLOW_KEYWORDS = ["follow", "theo dõi", "subscribe", "đăng ký", "theo dõi kênh", "đăng ký kênh"]  # Danh sách từ khóa
WHISPER_MODEL_PATH = r"D:\Python\LOGO\whisper_cache"  # Thư mục chứa model
WHISPER_MODEL_SIZE = "medium"  # Model size (tiny, base, small, medium, large)
CHECK_DURATION = 30  # Kiểm tra 30 giây cuối video

# === CẤU HÌNH TỰ ĐỘNG CẮT VIDEO ===
TRIM_ENABLE = True        # True = cắt video, False = giữ nguyên
TRIM_SECONDS = 0          # Số giây cần cắt ở cuối video

# === CẤU HÌNH NHẠC NỀN ===
BGM_ENABLE = False        # True = xử lý nhạc nền, False = giữ nguyên nhạc gốc
BGM_FOLDER = r"D:\Python\LOGO\BGM"   # Thư mục chứa file nhạc nền (.mp3, .wav, .m4a, .mp4, .mov, .mkv)
BGM_MODE = "replace"      # "mix" = trộn với tiếng gốc, "replace" = thay hoàn toàn tiếng gốc
BGM_VOLUME = 0.9          # Âm lượng nhạc nền (0.0 ~ 1.0)
VIDEO_VOLUME = 1.0        # Âm lượng tiếng gốc video khi BGM_MODE = "mix"

# === CẤU HÌNH GPU RENDERING ===
OUTRO_FOLDER = r"D:\Python\LOGO\outro"
USE_FFMPEG_GPU_RENDER = True  # True = FFmpeg (CPU overlay + NVENC), False = MoviePy


class LogoOverlayApp:
    def __init__(
        self,
        master,
        video_path,
        logo_paths,
        scale=0.3,
        bgm_enable=True,
        trim_seconds=0.0,
        available_outro_videos=None,
        selected_intro_path=None,
        selected_outro_path=None,
    ):
        self.master = master
        self.master.title("Chọn vị trí logo")
        self.scale = scale
        self.bgm_enable = bgm_enable  # Trạng thái bật/tắt nhạc nền
        self.trim_seconds = trim_seconds  # Số giây cần cắt ở cuối video
        self.available_outro_videos = available_outro_videos or []
        self.outro_option_map = {"Không dùng": ""}
        for clip_path in self.available_outro_videos:
            base_name = os.path.basename(clip_path)
            option_name = base_name
            duplicate_idx = 2
            while option_name in self.outro_option_map:
                option_name = f"{base_name} ({duplicate_idx})"
                duplicate_idx += 1
            self.outro_option_map[option_name] = clip_path

        self.intro_video_var = tk.StringVar(value="Không dùng")
        self.outro_video_var = tk.StringVar(value="Không dùng")
        for option_name, path_value in self.outro_option_map.items():
            if selected_intro_path and path_value == selected_intro_path:
                self.intro_video_var.set(option_name)
            if selected_outro_path and path_value == selected_outro_path:
                self.outro_video_var.set(option_name)
        self.skip_logo_var = tk.BooleanVar(value=False)
        
        # Hỗ trợ nhiều logo
        if isinstance(logo_paths, str):
            logo_paths = [logo_paths]
        self.logo_paths = logo_paths
        self.current_logo_index = 0
        self.logo_positions = []  # Lưu vị trí của từng logo
        
        # Load logo hiện tại
        self.logo_img = cv2.imread(self.logo_paths[self.current_logo_index], cv2.IMREAD_UNCHANGED)
        self.video = cv2.VideoCapture(video_path)
        if not self.video.isOpened():
            raise RuntimeError("Không mở được video để hiển thị preview.")

        preview_frame = self.get_preview_frame(self.video)
        self.video.release()
        self.video = None

        if preview_frame is None:
            raise RuntimeError("Không đọc được frame preview của video.")
        self.original_frame = preview_frame.copy()
        self.frame = cv2.resize(preview_frame, (0, 0), fx=scale, fy=scale)
        self.frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)

        # Mở rộng giao diện theo chiều ngang để dễ thao tác.
        win_w = max(1420, self.frame.shape[1] + 720)
        win_h = max(760, self.frame.shape[0] + 90)
        self.master.geometry(f"{win_w}x{win_h}")
        self.master.minsize(1280, 700)

        # === LAYOUT CHÍNH: Canvas bên trái, Controls bên phải ===
        main_frame = tk.Frame(master)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Canvas bên trái
        canvas_frame = tk.Frame(main_frame)
        canvas_frame.pack(side=tk.LEFT, padx=10, pady=10)
        
        self.canvas = tk.Canvas(canvas_frame, width=self.frame.shape[1], height=self.frame.shape[0], bg="black")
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
        
        # Drag & Drop state
        self.dragging = False
        self.drag_offset_x = 0
        self.drag_offset_y = 0
        
        # Resize handles
        self.resizing = None
        self.handle_size = 12
        self.handle_rects = []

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

        # Event bindings for drag-drop and resize
        self.canvas.bind("<Button-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<MouseWheel>", self.resize_logo)
        
        # Vẽ resize handles
        self.draw_resize_handles()

        # === PANEL ĐIỀU KHIỂN BÊN PHẢI ===
        control_panel = tk.Frame(main_frame, bg="#f0f0f0", relief=tk.RAISED, borderwidth=2, width=640)
        control_panel.pack(side=tk.RIGHT, fill=tk.BOTH, padx=10, pady=10, ipadx=15, ipady=15)
        control_panel.pack_propagate(False)
        
        # Tiêu đề
        title_label = tk.Label(control_panel, text="ĐIỀU KHIỂN", font=("Arial", 14, "bold"), bg="#f0f0f0")
        title_label.pack(pady=(0, 15))

        columns_frame = tk.Frame(control_panel, bg="#f0f0f0")
        columns_frame.pack(fill=tk.BOTH, expand=True)

        left_col = tk.Frame(columns_frame, bg="#f0f0f0")
        left_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))

        right_col = tk.Frame(columns_frame, bg="#f0f0f0")
        right_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))
        
        # === THÔNG TIN TRẠNG THÁI ===
        status_frame = tk.LabelFrame(left_col, text="Trạng thái", bg="#f0f0f0", font=("Arial", 10, "bold"))
        status_frame.pack(fill=tk.X, pady=(0, 15))
        
        # Logo hiện tại
        self.status_label = tk.Label(
            status_frame, 
            text=f"Logo: {self.current_logo_index + 1}/{len(self.logo_paths)}\n{os.path.basename(self.logo_paths[self.current_logo_index])}",
            bg="#f0f0f0",
            fg="#333",
            justify=tk.LEFT,
            font=("Arial", 9)
        )
        self.status_label.pack(anchor=tk.W, padx=10, pady=5)
        
        # Trạng thái BGM
        self.bgm_status_label = tk.Label(
            status_frame,
            text=f"🎵 Nhạc nền: {'BẬT' if self.bgm_enable else 'TẮT'}",
            bg="#f0f0f0",
            fg="green" if self.bgm_enable else "red",
            font=("Arial", 9, "bold")
        )
        self.bgm_status_label.pack(anchor=tk.W, padx=10, pady=5)
        
        # Trạng thái Trim
        self.trim_status_label = tk.Label(
            status_frame,
            text=f"✂️ Cắt video: {self.trim_seconds}s",
            bg="#f0f0f0",
            fg="#666",
            font=("Arial", 9)
        )
        self.trim_status_label.pack(anchor=tk.W, padx=10, pady=5)

        # === TÙY CHỌN LOGO / INTRO / OUTRO ===
        clip_mode_frame = tk.LabelFrame(right_col, text="Logo / Intro / Outro", bg="#f0f0f0", font=("Arial", 10, "bold"))
        clip_mode_frame.pack(fill=tk.X, pady=(0, 15))

        self.skip_logo_check = tk.Checkbutton(
            clip_mode_frame,
            text="Bỏ qua chèn logo vào video",
            variable=self.skip_logo_var,
            command=self.on_skip_logo_changed,
            bg="#f0f0f0",
            font=("Arial", 9, "bold")
        )
        self.skip_logo_check.pack(anchor=tk.W, padx=10, pady=(8, 6))

        clip_options = list(self.outro_option_map.keys())

        intro_row = tk.Frame(clip_mode_frame, bg="#f0f0f0")
        intro_row.pack(fill=tk.X, padx=10, pady=(0, 5))
        tk.Label(intro_row, text="Intro:", bg="#f0f0f0", font=("Arial", 9), width=8, anchor=tk.W).pack(side=tk.LEFT)
        self.intro_menu = tk.OptionMenu(intro_row, self.intro_video_var, *clip_options)
        self.intro_menu.config(width=28, font=("Arial", 9))
        self.intro_menu.pack(side=tk.LEFT, fill=tk.X, expand=True)

        outro_row = tk.Frame(clip_mode_frame, bg="#f0f0f0")
        outro_row.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Label(outro_row, text="Outro:", bg="#f0f0f0", font=("Arial", 9), width=8, anchor=tk.W).pack(side=tk.LEFT)
        self.outro_menu = tk.OptionMenu(outro_row, self.outro_video_var, *clip_options)
        self.outro_menu.config(width=28, font=("Arial", 9))
        self.outro_menu.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # === ĐIỀU CHỈNH TRIM ===
        trim_frame = tk.LabelFrame(left_col, text="Cắt video (giây)", bg="#f0f0f0", font=("Arial", 10, "bold"))
        trim_frame.pack(fill=tk.X, pady=(0, 15))
        
        trim_input_frame = tk.Frame(trim_frame, bg="#f0f0f0")
        trim_input_frame.pack(pady=8, padx=10)
        
        tk.Label(trim_input_frame, text="Cắt cuối:", bg="#f0f0f0", font=("Arial", 9)).pack(side=tk.LEFT, padx=(0, 5))
        
        # Input field cho trim seconds (cho phép số thập phân)
        self.trim_entry = tk.Entry(trim_input_frame, width=10, font=("Arial", 10))
        self.trim_entry.insert(0, str(self.trim_seconds))
        self.trim_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(trim_input_frame, text="giây", bg="#f0f0f0", font=("Arial", 9)).pack(side=tk.LEFT, padx=(5, 0))
        
        # Nút áp dụng
        apply_trim_btn = tk.Button(
            trim_input_frame,
            text="✓",
            command=self.update_trim_seconds,
            bg="#4CAF50",
            fg="white",
            font=("Arial", 9, "bold"),
            width=3
        )
        apply_trim_btn.pack(side=tk.LEFT, padx=5)
        
        # Hướng dẫn
        tk.Label(
            trim_frame,
            text="VD: 4.5 = cắt 4.5 giây, 0 = không cắt",
            bg="#f0f0f0",
            fg="#888",
            font=("Arial", 8, "italic")
        ).pack(pady=(0, 5))
        
        # === LOGO QUICK ACTIONS ===
        quick_actions_frame = tk.LabelFrame(right_col, text="Logo Quick Actions", bg="#f0f0f0", font=("Arial", 10, "bold"))
        quick_actions_frame.pack(fill=tk.X, pady=(0, 15))
        
        # 2 cột cho quick actions
        qa_grid = tk.Frame(quick_actions_frame, bg="#f0f0f0")
        qa_grid.pack(pady=8, padx=10)
        
        # Nút Full Width Top
        self.full_width_btn = tk.Button(
            qa_grid,
            text="📏 Full Width\nTop",
            command=self.set_full_width_top,
            bg="#9C27B0",
            fg="white",
            font=("Arial", 9, "bold"),
            relief=tk.RAISED,
            borderwidth=2,
            padx=8,
            pady=8,
            width=12,
            height=2
        )
        self.full_width_btn.grid(row=0, column=0, padx=5, pady=5)
        
        # Nút Center Horizontal
        self.center_btn = tk.Button(
            qa_grid,
            text="↔️ Center\nHorizontal",
            command=self.center_horizontal,
            bg="#673AB7",
            fg="white",
            font=("Arial", 9, "bold"),
            relief=tk.RAISED,
            borderwidth=2,
            padx=8,
            pady=8,
            width=12,
            height=2
        )
        self.center_btn.grid(row=0, column=1, padx=5, pady=5)
        
        # === CÁC NÚT CHỨC NĂNG (2 CỘT) ===
        buttons_frame = tk.LabelFrame(right_col, text="Controls", bg="#f0f0f0", font=("Arial", 10, "bold"))
        buttons_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Grid layout cho buttons
        btn_grid = tk.Frame(buttons_frame, bg="#f0f0f0")
        btn_grid.pack(pady=10, padx=10)
        
        # Nút bật/tắt nhạc nền (cột 1, hàng 1)
        self.bgm_toggle_button = tk.Button(
            btn_grid,
            text="🎵 BGM\nON/OFF",
            command=self.toggle_bgm,
            bg="#4CAF50" if self.bgm_enable else "#f44336",
            fg="white",
            font=("Arial", 9, "bold"),
            relief=tk.RAISED,
            borderwidth=3,
            padx=8,
            pady=8,
            width=12,
            height=2
        )
        self.bgm_toggle_button.grid(row=0, column=0, padx=5, pady=5)
        
        self.next_button = None

        # Nút lưu và tiếp tục (cột 2, hàng 1)
        if len(self.logo_paths) > 1:
            self.next_button = tk.Button(
                btn_grid,
                text="▶️ Next\nLogo",
                command=self.next_logo,
                bg="#2196F3",
                fg="white",
                font=("Arial", 9, "bold"),
                relief=tk.RAISED,
                borderwidth=3,
                padx=8,
                pady=8,
                width=12,
                height=2
            )
            self.next_button.grid(row=0, column=1, padx=5, pady=5)
        
        # Nút hoàn thành (full width, hàng 2)
        self.ok_button = tk.Button(
            btn_grid,
            text="✅ Hoàn Thành",
            command=self.save_and_exit,
            bg="#FF9800",
            fg="white",
            font=("Arial", 11, "bold"),
            relief=tk.RAISED,
            borderwidth=3,
            padx=10,
            pady=12,
            width=26
        )
        self.ok_button.grid(row=1, column=0, columnspan=2, padx=5, pady=10)
        
        # Hướng dẫn sử dụng
        help_frame = tk.LabelFrame(left_col, text="Hướng dẫn", bg="#f0f0f0", font=("Arial", 9, "bold"))
        help_frame.pack(fill=tk.X, pady=(10, 0))
        
        help_text = tk.Label(
            help_frame,
            text="• Click-hold-drag: Di chuyển\n• Kéo góc: Resize\n• Scroll: Resize nhanh",
            bg="#f0f0f0",
            fg="#555",
            justify=tk.LEFT,
            font=("Arial", 8)
        )
        help_text.pack(anchor=tk.W, padx=10, pady=8)
        
        self.result = None
        self.refresh_logo_status()
        self.on_skip_logo_changed()

    def get_preview_frame(self, video_capture, scan_seconds=3.0):
        """
        Lấy frame preview dễ nhìn:
        - Ưu tiên frame đầu tiên không đen trong vài giây đầu
        - Nếu không tìm được thì fallback frame đầu tiên đọc được
        """
        fps = video_capture.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0 or fps > 240:
            fps = 25.0
        total_frames = int(video_capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        # Lấy frame đầu làm fallback
        video_capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, first_frame = video_capture.read()
        if not ok or first_frame is None:
            return None

        max_scan_frame = int(scan_seconds * fps)
        step = max(1, int(fps // 5))  # sample khoảng 5 frame/giây
        candidate_indices = [0] + list(range(step, max_scan_frame + 1, step))

        for frame_idx in candidate_indices:
            if total_frames > 0 and frame_idx >= total_frames:
                break
            video_capture.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = video_capture.read()
            if not ok or frame is None:
                continue

            # Nhiều video social có frame 0 đen hoàn toàn/fade in -> bỏ qua
            mean_val = float(frame.mean())
            max_val = int(frame.max())
            if mean_val > 8.0 or max_val > 35:
                return frame

        return first_frame

    def toggle_bgm(self):
        """Bật/tắt nhạc nền"""
        self.bgm_enable = not self.bgm_enable
        
        # Cập nhật màu nút
        new_color = "#4CAF50" if self.bgm_enable else "#f44336"
        self.bgm_toggle_button.config(bg=new_color)
        
        # Cập nhật label trạng thái
        self.bgm_status_label.config(
            text=f"🎵 Nhạc nền: {'BẬT' if self.bgm_enable else 'TẮT'}",
            fg="green" if self.bgm_enable else "red"
        )

    def refresh_logo_status(self):
        """Làm mới text trạng thái logo."""
        if self.skip_logo_var.get():
            status_text = "Logo: Bỏ qua chèn logo"
        else:
            status_text = (
                f"Logo: {self.current_logo_index + 1}/{len(self.logo_paths)}\n"
                f"{os.path.basename(self.logo_paths[self.current_logo_index])}"
            )
        self.status_label.config(text=status_text)

    def on_skip_logo_changed(self):
        """Bật/tắt chế độ bỏ qua logo."""
        skip_logo = self.skip_logo_var.get()
        if skip_logo:
            self.dragging = False
            self.resizing = None
        self.refresh_logo_status()

        control_state = tk.DISABLED if skip_logo else tk.NORMAL
        self.full_width_btn.config(state=control_state)
        self.center_btn.config(state=control_state)
        if self.next_button is not None:
            self.next_button.config(state=control_state)

        canvas_state = tk.HIDDEN if skip_logo else tk.NORMAL
        self.canvas.itemconfig(self.rect, state=canvas_state)
        self.canvas.itemconfig(self.logo_image_id, state=canvas_state)
        for handle in getattr(self, "handle_items", []):
            self.canvas.itemconfig(handle, state=canvas_state)

    def get_selected_clip_path(self, clip_var):
        """Lấy đường dẫn thật từ lựa chọn OptionMenu."""
        selected_name = clip_var.get()
        selected_path = self.outro_option_map.get(selected_name, "")
        return selected_path or None
    
    def update_trim_seconds(self):
        """Cập nhật số giây cần cắt từ input field"""
        try:
            value = float(self.trim_entry.get())
            if value < 0:
                raise ValueError("Giá trị phải >= 0")
            self.trim_seconds = value
            self.trim_status_label.config(text=f"✂️ Cắt video: {self.trim_seconds}s")
            print(f"✂️ Đã cập nhật: Cắt {self.trim_seconds}s ở cuối video")
        except ValueError as e:
            # Reset về giá trị cũ nếu input không hợp lệ
            self.trim_entry.delete(0, tk.END)
            self.trim_entry.insert(0, str(self.trim_seconds))
            print(f"⚠️ Giá trị không hợp lệ: {e}")
    
    def get_resized_logo_image(self):
        logo_rgba = cv2.cvtColor(self.logo_img, cv2.COLOR_BGRA2RGBA)
        pil_logo = PILImage.fromarray(logo_rgba).resize(
            (self.logo_w, self.logo_h), resample=PILImage.Resampling.LANCZOS
        )
        return ImageTk.PhotoImage(pil_logo)

    def on_mouse_down(self, event):
        """Xử lý khi nhấn chuột - bắt đầu drag hoặc resize"""
        if self.skip_logo_var.get():
            return

        # Kiểm tra xem có click vào handle không
        for i, (hx, hy, handle_name) in enumerate(self.handle_rects):
            if abs(event.x - hx) < self.handle_size and abs(event.y - hy) < self.handle_size:
                self.resizing = handle_name
                self.resize_start_x = event.x
                self.resize_start_y = event.y
                self.resize_start_logo_x = self.logo_x
                self.resize_start_logo_y = self.logo_y
                self.resize_start_logo_w = self.logo_w
                self.resize_start_logo_h = self.logo_h
                return
        
        # Kiểm tra xem có click vào logo không
        if (self.logo_x <= event.x <= self.logo_x + self.logo_w and
            self.logo_y <= event.y <= self.logo_y + self.logo_h):
            self.dragging = True
            self.drag_offset_x = event.x - self.logo_x
            self.drag_offset_y = event.y - self.logo_y
    
    def on_mouse_drag(self, event):
        """Xử lý khi kéo chuột - di chuyển hoặc resize logo"""
        if self.skip_logo_var.get():
            return

        if self.resizing:
            # Resize logic
            dx = event.x - self.resize_start_x
            dy = event.y - self.resize_start_y
            
            if self.resizing == "bottom_right":
                new_w = max(20, self.resize_start_logo_w + dx)
                new_h = max(20, self.resize_start_logo_h + dy)
            elif self.resizing == "bottom_left":
                new_w = max(20, self.resize_start_logo_w - dx)
                new_h = max(20, self.resize_start_logo_h + dy)
                self.logo_x = self.resize_start_logo_x + dx
            elif self.resizing == "top_right":
                new_w = max(20, self.resize_start_logo_w + dx)
                new_h = max(20, self.resize_start_logo_h - dy)
                self.logo_y = self.resize_start_logo_y + dy
            elif self.resizing == "top_left":
                new_w = max(20, self.resize_start_logo_w - dx)
                new_h = max(20, self.resize_start_logo_h - dy)
                self.logo_x = self.resize_start_logo_x + dx
                self.logo_y = self.resize_start_logo_y + dy
            
            self.logo_w = int(new_w)
            self.logo_h = int(new_h)
            self.redraw()
            
        elif self.dragging:
            # Drag logic
            self.logo_x = event.x - self.drag_offset_x
            self.logo_y = event.y - self.drag_offset_y
            
            # Kiểm tra căn giữa
            center_x = self.frame.shape[1] // 2
            center_y = self.frame.shape[0] // 2
            logo_center_x = self.logo_x + self.logo_w // 2
            logo_center_y = self.logo_y + self.logo_h // 2
            
            self.canvas.itemconfig(
                self.vertical_line,
                fill="red" if abs(logo_center_x - center_x) < 5 else "gray"
            )
            self.canvas.itemconfig(
                self.horizontal_line,
                fill="red" if abs(logo_center_y - center_y) < 5 else "gray"
            )
            
            self.redraw()
    
    def on_mouse_up(self, event):
        """Xử lý khi thả chuột - kết thúc drag/resize"""
        self.dragging = False
        self.resizing = None
    
    def set_full_width_top(self):
        """Đặt logo full width ở vị trí top"""
        if self.skip_logo_var.get():
            return

        # Lấy aspect ratio của logo
        logo_pil = PILImage.open(self.logo_paths[self.current_logo_index])
        logo_aspect = logo_pil.size[0] / logo_pil.size[1]
        
        self.logo_x = 0
        self.logo_y = 0
        self.logo_w = self.frame.shape[1]
        self.logo_h = int(self.logo_w / logo_aspect)
        self.redraw()
        print("📏 Logo đặt full width ở top")
    
    def center_horizontal(self):
        """Căn giữa logo theo chiều ngang"""
        if self.skip_logo_var.get():
            return

        center_x = self.frame.shape[1] // 2
        self.logo_x = center_x - self.logo_w // 2
        self.redraw()
        print("↔️ Logo căn giữa theo chiều ngang")

    def resize_logo(self, event):
        if self.skip_logo_var.get():
            return

        delta = 10 if event.delta > 0 else -10
        self.logo_w = max(20, self.logo_w + delta)
        self.logo_h = max(20, self.logo_h + delta)
        self.redraw()
    
    def draw_resize_handles(self):
        """Vẽ 4 handles ở góc logo để resize"""
        # Xóa handles cũ
        for item in getattr(self, 'handle_items', []):
            self.canvas.delete(item)
        
        self.handle_items = []
        self.handle_rects = []
        
        # 4 góc
        corners = {
            'top_left': (self.logo_x, self.logo_y),
            'top_right': (self.logo_x + self.logo_w, self.logo_y),
            'bottom_left': (self.logo_x, self.logo_y + self.logo_h),
            'bottom_right': (self.logo_x + self.logo_w, self.logo_y + self.logo_h)
        }
        
        for name, (x, y) in corners.items():
            handle = self.canvas.create_rectangle(
                x - self.handle_size//2, y - self.handle_size//2,
                x + self.handle_size//2, y + self.handle_size//2,
                fill="blue", outline="white", width=2
            )
            self.handle_items.append(handle)
            self.handle_rects.append((x, y, name))

    def redraw(self):
        if self.skip_logo_var.get():
            return

        self.canvas.coords(
            self.rect,
            self.logo_x, self.logo_y,
            self.logo_x + self.logo_w,
            self.logo_y + self.logo_h
        )
        self.tk_logo = self.get_resized_logo_image()
        self.canvas.itemconfig(self.logo_image_id, image=self.tk_logo)
        self.canvas.coords(self.logo_image_id, self.logo_x, self.logo_y)
        self.draw_resize_handles()  # Vẽ lại handles

    def next_logo(self):
        """Lưu vị trí logo hiện tại và chuyển sang logo tiếp theo"""
        if self.skip_logo_var.get():
            return

        # Lưu vị trí logo hiện tại
        current_position = {
            "logo_path": self.logo_paths[self.current_logo_index],
            "x_pct": self.logo_x / self.frame.shape[1],
            "y_pct": self.logo_y / self.frame.shape[0],
            "w_pct": self.logo_w / self.frame.shape[1],
            "h_pct": self.logo_h / self.frame.shape[0],
        }
        self.logo_positions.append(current_position)
        
        # Chuyển sang logo tiếp theo
        self.current_logo_index += 1
        
        if self.current_logo_index < len(self.logo_paths):
            # Load logo mới
            self.logo_img = cv2.imread(self.logo_paths[self.current_logo_index], cv2.IMREAD_UNCHANGED)
            
            # Reset vị trí mặc định cho logo mới (có thể điều chỉnh)
            self.logo_x = 50 + (self.current_logo_index * 120)  # Offset một chút để không trùng
            self.logo_y = 50 + (self.current_logo_index * 120)
            
            # Cập nhật label
            self.refresh_logo_status()
            
            # Nếu đây là logo cuối, ẩn nút "Tiếp theo"
            if self.current_logo_index == len(self.logo_paths) - 1:
                self.next_button.grid_remove()
            
            # Vẽ lại logo
            self.redraw()
    
    def save_and_exit(self):
        if self.skip_logo_var.get():
            final_positions = []
        else:
            # Lưu vị trí logo hiện tại (logo cuối cùng)
            current_position = {
                "logo_path": self.logo_paths[self.current_logo_index],
                "x_pct": self.logo_x / self.frame.shape[1],
                "y_pct": self.logo_y / self.frame.shape[0],
                "w_pct": self.logo_w / self.frame.shape[1],
                "h_pct": self.logo_h / self.frame.shape[0],
            }
            self.logo_positions.append(current_position)
            final_positions = self.logo_positions
        
        # Trả về danh sách tất cả vị trí logo, trạng thái BGM và trim seconds
        self.result = {
            "positions": final_positions,
            "bgm_enable": self.bgm_enable,
            "trim_seconds": self.trim_seconds,
            "skip_logo": self.skip_logo_var.get(),
            "intro_path": self.get_selected_clip_path(self.intro_video_var),
            "outro_path": self.get_selected_clip_path(self.outro_video_var),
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


def render_video_with_logo(video_path, logo_positions_list, output_path, mode="fit", bgm_path=None, bgm_enabled=True, trim_seconds=0.0):
    """
    Render video với nhiều logo
    logo_positions_list: list of dict, mỗi dict chứa 'logo_path', 'x_pct', 'y_pct', 'w_pct', 'h_pct'
    bgm_enabled: bool - sử dụng nhạc nền hay giữ nguyên audio gốc (từ GUI)
    trim_seconds: float - số giây cần cắt ở cuối video (từ GUI)
    """
    video = VideoFileClip(video_path, audio=True)

    # ✂️ Cắt video nếu trim_seconds > 0 và video đủ dài
    if trim_seconds > 0 and video.duration > trim_seconds:
        print(f"✂️ Cắt bỏ {trim_seconds}s cuối khỏi video {os.path.basename(video_path)}")
        video = video.subclip(0, video.duration - trim_seconds)
    elif trim_seconds > 0:
        print(f"⚠️ Video {os.path.basename(video_path)} ngắn hơn {trim_seconds}s, không cắt.")

    vw, vh = video.size
    
    # Quan trọng: bỏ audio khỏi clip hình ảnh để tránh dính audio gốc vào CompositeVideoClip
    video_visual = video.without_audio()
    
    # Danh sách các logo clip
    logo_clips = []
    
    # Tạo ImageClip cho từng logo
    for logo_config in logo_positions_list:
        logo_path = logo_config["logo_path"]
        x = logo_config["x_pct"] * vw
        y = logo_config["y_pct"] * vh
        w_box = logo_config["w_pct"] * vw
        h_box = logo_config["h_pct"] * vh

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

        logo_clip = (
            ImageClip(logo_path)
            .resize(newsize=(int(nw), int(nh)))
            .set_position((ox, oy))
            .set_duration(video.duration)
        )
        logo_clips.append(logo_clip)
    
    # Composite: video gốc + tất cả các logo
    final = CompositeVideoClip([video_visual] + logo_clips, size=(vw, vh))

    # ===== XỬ LÝ AUDIO (bgm_enabled từ GUI quyết định) =====
    if bgm_enabled:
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

    # ===== GPU / CPU render tối ưu =====
    codec = GPU_CODEC if GPU_CODEC else "libx264"
    ff_args = []
    if "nvenc" in (codec or ""):
        ff_args = [
            "-preset", "p7",           # Tối ưu: p7 = fastest, max GPU utilization
            "-rc", "vbr",
            "-cq", "19",
            "-b:v", "6M",
            "-maxrate", "8M",
            "-bufsize", "12M"
        ]
    elif codec in ("h264_qsv", "h264_amf"):
        ff_args = ["-b:v", "6M", "-maxrate", "8M", "-bufsize", "12M"]

    try:
        # GPU encoding - không dùng threads (pure GPU)
        print(f">>> Using codec: {codec}")
        print(f">>> FFmpeg params: {ff_args}")
        
        # Conditional kwargs: chỉ truyền preset cho CPU
        write_kwargs = {
            "codec": codec,
            "audio_codec": "aac",
            "logger": "bar",
            "ffmpeg_params": ff_args + [
                "-pix_fmt", "yuv420p",
                "-profile:v", "high",
                "-movflags", "+faststart"
            ]
        }
        
        # Chỉ thêm preset nếu dùng CPU (libx264)
        if codec == "libx264":
            write_kwargs["preset"] = "ultrafast"
        
        final.write_videofile(output_path, **write_kwargs)
    except Exception as e:
        print(f"⚠️ GPU render lỗi ({e}), fallback sang CPU (libx264)...")
        # CPU fallback - dùng threads
        final.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            threads=4,                 # CPU cần threads
            preset='medium',           # CPU preset
            logger='bar',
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


def get_all_logos_from_folder(logo_folder, extensions=(".png", ".jpg", ".jpeg")):
    """Lấy tất cả logo từ thư mục"""
    logos = [
        os.path.join(logo_folder, f) 
        for f in os.listdir(logo_folder) 
        if f.lower().endswith(extensions)
    ]
    if not logos:
        raise FileNotFoundError("❌ Không tìm thấy logo nào trong thư mục.")
    return logos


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


def pick_default_video(video_paths, keyword):
    """Ưu tiên file có chứa keyword trong tên, nếu không có thì trả về None."""
    kw = (keyword or "").strip().lower()
    if not kw:
        return None
    for video_path in video_paths:
        if kw in os.path.basename(video_path).lower():
            return video_path
    return None


def append_intro_outro_to_video(main_video_path, output_path, intro_path=None, outro_path=None):
    """
    Ghép intro/main/outro bằng MoviePy.
    Intro và outro đều có thể None.
    """
    clip_paths = []
    if intro_path:
        clip_paths.append(intro_path)
    clip_paths.append(main_video_path)
    if outro_path:
        clip_paths.append(outro_path)

    opened_clips = []
    final_clip = None
    try:
        for clip_path in clip_paths:
            opened_clips.append(VideoFileClip(clip_path))

        final_clip = concatenate_videoclips(opened_clips, method="compose")

        codec = GPU_CODEC if GPU_CODEC else "libx264"
        ff_args = []
        if "nvenc" in (codec or ""):
            ff_args = [
                "-preset", "p7",
                "-rc", "vbr",
                "-cq", "19",
                "-b:v", "6M",
                "-maxrate", "8M",
                "-bufsize", "12M",
            ]
        elif codec in ("h264_qsv", "h264_amf"):
            ff_args = ["-b:v", "6M", "-maxrate", "8M", "-bufsize", "12M"]

        write_kwargs = {
            "codec": codec,
            "audio_codec": "aac",
            "logger": "bar",
            "ffmpeg_params": ff_args + [
                "-pix_fmt", "yuv420p",
                "-profile:v", "high",
                "-movflags", "+faststart",
            ],
        }
        if codec == "libx264":
            write_kwargs["preset"] = "ultrafast"

        print(f"🎞️ Ghép intro/outro: {os.path.basename(output_path)}")
        final_clip.write_videofile(output_path, **write_kwargs)
    except Exception as e:
        print(f"⚠️ Lỗi ghép intro/outro ({e}), fallback CPU...")
        if final_clip is not None:
            final_clip.write_videofile(
                output_path,
                codec="libx264",
                audio_codec="aac",
                threads=4,
                preset="medium",
                logger="bar",
                ffmpeg_params=[
                    "-pix_fmt", "yuv420p",
                    "-profile:v", "high",
                    "-movflags", "+faststart",
                ],
            )
        else:
            raise
    finally:
        if final_clip is not None:
            final_clip.close()
        for clip in opened_clips:
            clip.close()


def detect_follow_keyword(video_path, check_duration=CHECK_DURATION, keywords=FOLLOW_KEYWORDS):
    """
    Phát hiện từ khóa 'follow' trong N giây cuối video bằng Whisper
    Returns: dict chứa thông tin phát hiện và số giây cần cắt
    """
    default_result = {
        "trim_seconds": 0,
        "matched": False,
        "keyword": "",
        "sentence": "",
        "actual_time": None,
    }

    if not AUTO_DETECT_FOLLOW:
        return default_result
    
    try:
        print(f"🎙️ Đang phân tích audio: {os.path.basename(video_path)}")
        
        # Get video duration
        video = VideoFileClip(video_path)
        duration = video.duration
        clip = None
        
        # Extract audio từ N giây cuối (tối ưu performance)
        if duration <= check_duration:
            # Video ngắn, dùng toàn bộ
            start_time = 0
            audio_clip = video.audio
        else:
            # Chỉ lấy N giây cuối
            start_time = duration - check_duration
            clip = video.subclip(start_time, duration)
            audio_clip = clip.audio
        
        # Export audio tạm
        temp_audio = "temp_whisper_audio.wav"
        audio_clip.write_audiofile(temp_audio, verbose=False, logger=None)
        if clip is not None:
            clip.close()
        video.close()
        
        # Load Whisper model
        print(f"   Loading Whisper {WHISPER_MODEL_SIZE} model...")
        model = whisper.load_model(WHISPER_MODEL_SIZE, download_root=WHISPER_MODEL_PATH)
        
        # Move model to GPU nếu có
        device = "cuda" if torch.cuda.is_available() else "cpu"
        if device == "cuda":
            model = model.to("cuda")
            print(f"   🚀 Sử dụng GPU (CUDA) cho Whisper")
        else:
            print(f"   ⚠️ GPU không khả dụng, dùng CPU")
        
        # Transcribe với word timestamps
        # Note: word_timestamps có thể không được hỗ trợ ở một số phiên bản
        try:
            result = model.transcribe(
                temp_audio,
                language=None,  # Auto-detect
                word_timestamps=True,
                fp16=(device == "cuda")  # GPU: fp16, CPU: fp32
            )
        except TypeError:
            # Fallback nếu word_timestamps không được hỗ trợ
            print(f"   ⚠️ word_timestamps không hỗ trợ, dùng segment timestamps")
            result = model.transcribe(
                temp_audio,
                language=None,
                fp16=(device == "cuda")
            )
        
        # Cleanup
        if os.path.exists(temp_audio):
            os.remove(temp_audio)
        
        # Tìm keywords trong transcript
        print(f"   🔍 Tìm kiếm trong {len(result['segments'])} đoạn...")
        for segment in result["segments"]:
            text_lower = segment["text"].lower()
            print(f"   📄 [{segment['start']:.1f}s]: \"{segment['text'].strip()}\"")
            
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    # Tính thời gian thực trong video
                    actual_time = start_time + segment["start"]
                    
                    # Lùi về trước 0.2s để cắt sạch
                    buffer_time = 0.2
                    cut_time = max(0, actual_time - buffer_time)
                    trim_seconds = duration - cut_time
                    
                    print(f"   ✅ Phát hiện '{keyword}' tại {actual_time:.1f}s")
                    print(f"   ✂️ Cắt tại {cut_time:.1f}s (lùi {buffer_time}s) → Cắt {trim_seconds:.2f}s")
                    return {
                        "trim_seconds": trim_seconds,
                        "matched": True,
                        "keyword": keyword,
                        "sentence": segment["text"].strip(),
                        "actual_time": actual_time,
                    }
        
        print(f"   ℹ️ Không tìm thấy từ khóa 'follow' trong {check_duration}s cuối")
        return default_result
        
    except Exception as e:
        print(f"   ⚠️ Lỗi Whisper detection: {e}")
        return default_result


def append_follow_keyword_log(log_file_path, video_goc_link, video_logo_link, detected_sentence):
    with open(log_file_path, "a", encoding="utf-8") as log_file:
        log_file.write(f"VideoGOc: {video_goc_link}\n")
        log_file.write(f"VideoLogo: {video_logo_link}\n")
        log_file.write(f"Câu chứa từ khóa phát hiện: {detected_sentence}\n\n")


def run_logo_overlay_selector(
    video_path,
    logo_paths,
    bgm_enable=True,
    trim_seconds=0.0,
    available_outro_videos=None,
    selected_intro_path=None,
    selected_outro_path=None,
):
    """
    Mở GUI để chọn vị trí cho tất cả logo, chọn chế độ BGM và trim duration
    logo_paths: string (1 logo) hoặc list of strings (nhiều logo)
    bgm_enable: bool - trạng thái ban đầu của BGM
    trim_seconds: float - số giây cần cắt ở cuối (mặc định 0 = không cắt)
    """
    root = tk.Tk()
    app = LogoOverlayApp(
        root,
        video_path,
        logo_paths,
        bgm_enable=bgm_enable,
        trim_seconds=trim_seconds,
        available_outro_videos=available_outro_videos,
        selected_intro_path=selected_intro_path,
        selected_outro_path=selected_outro_path,
    )
    root.mainloop()
    return app.result


def render_video_with_ffmpeg_gpu(video_path, logo_positions_list, output_path, trim_seconds=0.0, bgm_path=None, bgm_enabled=False):
    """
    Render video với logo overlay bằng FFmpeg
    CPU overlay + NVENC GPU encode (ổn định và nhanh)
    """
    print(f"🚀 FFmpeg Rendering: {os.path.basename(video_path)}")
    
    # Get video info
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-of", "csv=p=0",
        video_path
    ]
    result = subprocess.run(probe_cmd, capture_output=True, text=True, check=True)
    info = result.stdout.strip().split(',')
    vw = int(info[0])
    vh = int(info[1])
    duration = float(info[2]) if len(info) > 2 else 0
    
    # Build FFmpeg command
    inputs = ["-i", video_path]
    
    # Add logo inputs
    for logo_cfg in logo_positions_list:
        inputs.extend(["-i", logo_cfg["logo_path"]])
    
    # Build filter_complex for overlays
    # Format: [logo]format=rgba,scale=W:H[scaled]; [base][scaled]overlay=X:Y[out]
    has_logo = len(logo_positions_list) > 0
    filters = []
    prev_label = "[0:v]"

    for i, logo_cfg in enumerate(logo_positions_list):
        # Calculate pixel positions
        x = int(logo_cfg["x_pct"] * vw)
        y = int(logo_cfg["y_pct"] * vh)
        w = int(logo_cfg["w_pct"] * vw)
        h = int(logo_cfg["h_pct"] * vh)

        scaled_label = f"[lg{i+1}s]"
        out_label = f"[v{i+1}]"

        # Format logo to RGBA and scale
        filters.append(f"[{i+1}:v]format=rgba,scale={w}:{h}{scaled_label}")

        # Overlay on previous video
        filters.append(f"{prev_label}{scaled_label}overlay={x}:{y}:format=auto{out_label}")

        prev_label = out_label

    final_label = prev_label
    audio_map = "0:a?"
    trim_duration = None

    # Trim if needed
    if trim_seconds > 0 and duration > trim_seconds:
        trim_duration = duration - trim_seconds
        if has_logo:
            trim_label = "[vfinal]"
            filters.append(f"{final_label}trim=0:{trim_duration},setpts=PTS-STARTPTS{trim_label}")
            final_label = trim_label

            # Also trim audio
            audio_trim_label = "[afinal]"
            filters.append(f"[0:a]atrim=0:{trim_duration},asetpts=PTS-STARTPTS{audio_trim_label}")
            audio_map = audio_trim_label

        print(f"   ✂️ Cắt {trim_seconds:.2f}s cuối (video duration: {duration:.2f}s → {trim_duration:.2f}s)")
    elif trim_seconds > 0:
        print(f"   ⚠️ Video quá ngắn ({duration:.2f}s), không cắt")

    use_filter_complex = len(filters) > 0
    filter_str = ";".join(filters) if use_filter_complex else ""

    if use_filter_complex:
        print(f"   🔍 Filter: {filter_str[:200]}...")

    # Build full command
    cmd = ["ffmpeg", "-y", *inputs]
    if use_filter_complex:
        cmd.extend(["-filter_complex", filter_str, "-map", final_label, "-map", audio_map])
    else:
        cmd.extend(["-map", "0:v", "-map", "0:a?"])
        if trim_duration is not None:
            cmd.extend(["-t", f"{trim_duration}"])

    cmd.extend(
        [
            "-c:v", "h264_nvenc",
            "-preset", "p7",
            "-rc", "vbr",
            "-cq", "19",
            "-b:v", "6M",
            "-maxrate", "8M",
            "-bufsize", "12M",
            "-c:a", "aac",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            output_path,
        ]
    )
    
    print(f"   🎬 Pipeline: CPU Overlay + NVENC Encode")
    subprocess.run(cmd, check=True)
    print(f"   ✅ Rendered: {os.path.basename(output_path)}")



def main():
    input_folder = r"D:\Python\LOGO\VIDEOGOC"
    output_folder = r"D:\Python\LOGO\VIDEOLOGO"
    logo_folder = r"D:\Python\LOGO\logo"
    outro_folder = OUTRO_FOLDER

    if not os.path.isdir(input_folder):
        print("❌ Thư mục VIDEO GỐC không tồn tại.")
        return

    videos = list_videos_in_folder(input_folder)
    if not videos:
        print("❌ Không tìm thấy video nào trong thư mục.")
        return

    available_outro_videos = []
    if os.path.isdir(outro_folder):
        available_outro_videos = list_videos_in_folder(outro_folder)
    else:
        print(f"⚠️ Không tìm thấy thư mục outro: {outro_folder}")

    default_intro_path = pick_default_video(available_outro_videos, "intro")
    default_outro_path = pick_default_video(available_outro_videos, "outro")

    print(f"⚙️ Trim Mode: {'BẬT' if TRIM_ENABLE else 'TẮT'} ({TRIM_SECONDS}s nếu bật)")
    print(f"🎵 BGM Mode: {'BẬT' if BGM_ENABLE else 'TẮT'} - {BGM_MODE}\n")

    # Lấy TẤT CẢ logo từ thư mục
    all_logos = get_all_logos_from_folder(logo_folder)
    print(f"🎯 Tìm thấy {len(all_logos)} logo:")
    for idx, logo in enumerate(all_logos, 1):
        print(f"   {idx}. {os.path.basename(logo)}")

    if available_outro_videos:
        print(f"🎞️ Tìm thấy {len(available_outro_videos)} video trong thư mục outro:")
        for idx, clip_path in enumerate(available_outro_videos, 1):
            print(f"   {idx}. {os.path.basename(clip_path)}")
    else:
        print("ℹ️ Không có video trong thư mục outro.")
    
    # Chọn vị trí cho TẤT CẢ logo bằng cách dùng video đầu tiên
    print(f"\n📍 Chọn vị trí cho {len(all_logos)} logo từ video đầu tiên...")
    result = run_logo_overlay_selector(
        videos[0],
        all_logos,
        bgm_enable=BGM_ENABLE,
        trim_seconds=TRIM_SECONDS,
        available_outro_videos=available_outro_videos,
        selected_intro_path=default_intro_path,
        selected_outro_path=default_outro_path,
    )
    
    if not result:
        print("❌ Bạn chưa chọn vị trí logo.")
        return
    
    logo_positions = result["positions"]
    bgm_enabled = result["bgm_enable"]
    trim_seconds = result["trim_seconds"]
    skip_logo = result.get("skip_logo", False)
    intro_path = result.get("intro_path")
    outro_path = result.get("outro_path")
    
    print(f"✅ Đã lưu vị trí cho {len(logo_positions)} logo")
    print(f"🎵 Chế độ nhạc nền: {'BẬT' if bgm_enabled else 'TẮT (giữ nguyên âm thanh gốc)'}")
    print(f"✂️ Cắt cuối video: {trim_seconds}s")
    print(f"🏷️ Chèn logo: {'BỎ QUA' if skip_logo else 'BẬT'}")
    print(f"🎬 Intro: {os.path.basename(intro_path) if intro_path else 'Không dùng'}")
    print(f"🎬 Outro: {os.path.basename(outro_path) if outro_path else 'Không dùng'}\n")

    # Tạo thư mục output và xoá file cũ
    os.makedirs(output_folder, exist_ok=True)
    for file in os.listdir(output_folder):
        file_path = os.path.join(output_folder, file)
        if os.path.isfile(file_path):
            os.remove(file_path)
    print("🧹 Đã xóa toàn bộ video cũ trong VIDEOLOGO")
    follow_log_path = os.path.join(output_folder, "follow_keyword_log.txt")

    effective_logo_positions = [] if skip_logo else logo_positions

    # Xử lý từng video với TẤT CẢ logo
    for video_path in videos:
        filename = os.path.basename(video_path)
        
        # === AUTO-DETECT "FOLLOW" VỚI WHISPER ===
        follow_detection = {
            "trim_seconds": 0,
            "matched": False,
            "keyword": "",
            "sentence": "",
            "actual_time": None,
        }
        if AUTO_DETECT_FOLLOW:
            follow_detection = detect_follow_keyword(video_path)
        auto_trim = follow_detection["trim_seconds"]
        
        # Quyết định trim duration
        if auto_trim > 0:
            final_trim = auto_trim
            print(f"🎯 Sử dụng: Auto-detect Whisper → {final_trim:.2f}s")
        else:
            final_trim = trim_seconds  # Từ GUI
            if final_trim > 0:
                print(f"🎯 Sử dụng: GUI manual → {final_trim:.2f}s")
        
        # Nếu dùng nhạc nền thì chọn một track random
        bgm_path = None
        if bgm_enabled:
            try:
                bgm_path = get_random_bgm_from_folder(BGM_FOLDER)
                print(f"🎵 Nhạc nền: {os.path.basename(bgm_path)}")
            except Exception as e:
                print(f"⚠️ Lỗi nhạc nền: {e}. Sẽ dùng audio gốc.")

        filename = os.path.basename(video_path)
        output_path = os.path.join(output_folder, filename)
        render_output_path = output_path
        need_concat_intro_outro = bool(intro_path or outro_path)
        if need_concat_intro_outro:
            render_output_path = os.path.join(output_folder, f"__base__{filename}")
        
        logo_names = ", ".join([os.path.basename(lp["logo_path"]) for lp in effective_logo_positions]) if effective_logo_positions else "KHONG CHEN LOGO"
        print(f"🛠 Đang xử lý: {filename} với {len(effective_logo_positions)} logo: {logo_names}")
        
        # === RENDER: FFmpeg GPU hoặc MoviePy ===
        if USE_FFMPEG_GPU_RENDER:
            # GPU-accelerated rendering (nhanh 5-10x)
            try:
                render_video_with_ffmpeg_gpu(
                    video_path, 
                    effective_logo_positions, 
                    render_output_path,
                    trim_seconds=final_trim
                )
            except Exception as e:
                print(f"   ⚠️ FFmpeg GPU lỗi ({e}), fallback sang MoviePy...")
                render_video_with_logo(
                    video_path, 
                    effective_logo_positions, 
                    render_output_path, 
                    bgm_path=bgm_path, 
                    bgm_enabled=bgm_enabled, 
                    trim_seconds=final_trim
                )
        else:
            # CPU MoviePy rendering (chậm hơn)
            render_video_with_logo(
                video_path, 
                effective_logo_positions, 
                render_output_path, 
                bgm_path=bgm_path, 
                bgm_enabled=bgm_enabled, 
                trim_seconds=final_trim
            )

        if need_concat_intro_outro:
            append_intro_outro_to_video(
                render_output_path,
                output_path,
                intro_path=intro_path,
                outro_path=outro_path,
            )
            if os.path.exists(render_output_path):
                os.remove(render_output_path)

        if follow_detection["matched"]:
            detected_sentence = follow_detection["sentence"] or "(không có nội dung)"
            append_follow_keyword_log(
                follow_log_path,
                video_path,
                output_path,
                detected_sentence,
            )
            print(f"📝 Đã ghi log FOLLOW vào: {follow_log_path}")

    print("\n✅ Hoàn tất! Toàn bộ video đã được xuất ra:", output_folder)



if __name__ == "__main__":
    main()

