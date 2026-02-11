# 🎬 Video Processing Toolkit

Bộ công cụ Python tự động hóa quy trình xử lý video: tải video từ mạng xã hội, đổi tên hàng loạt, và thêm logo/nhạc nền.

---

## 📁 Cấu trúc dự án

```
LOGO/
├── DownloadVideo.py      # Tải video từ Facebook/YouTube
├── LayTen.py             # Tạo danh sách tên video từ thư mục
├── DoiTen.py             # Đổi tên video hàng loạt theo Excel
├── LogoOverlayApp.py     # Thêm logo + nhạc nền vào video (chính)
├── logoOverlaymode2App.py # Tải lại video lỗi
├── danhsach.txt          # Danh sách link video cần tải
├── danhsach_video.xlsx   # File Excel chứa tên video gốc và tên mới
├── facebook_cookies.txt  # Cookie Facebook (để tải video riêng tư)
├── myenv/                # Virtual environment Python
├── VIDEOGOC/             # Thư mục chứa video gốc (input)
├── VIDEOLOGO/            # Thư mục chứa video đã xử lý (output)
├── logo/                 # Thư mục chứa file logo (.png, .jpg)
└── BGM/                  # Thư mục chứa nhạc nền (.mp3, .wav, .m4a)
```

---

## 🚀 Hướng dẫn cài đặt

### 1. Yêu cầu hệ thống
- Python 3.8+
- FFmpeg (đã cài và thêm vào PATH)
- GPU NVIDIA (khuyến nghị) - hỗ trợ render nhanh với NVENC

### 2. Cài đặt thư viện

```bash
# Tạo virtual environment (nếu chưa có)
python -m venv myenv

# Kích hoạt virtual environment
myenv\Scripts\activate   # Windows
# hoặc
source myenv/bin/activate  # Linux/Mac

# Cài đặt các thư viện cần thiết
pip install yt-dlp opencv-python pillow moviepy pandas openpyxl
```

---

## 📖 Hướng dẫn sử dụng

### 🔽 Bước 1: Tải video (`DownloadVideo.py`)

1. Thêm link video vào file `danhsach.txt` (mỗi link 1 dòng)
2. Nếu tải từ Facebook, cần xuất cookie vào file `facebook_cookies.txt`
3. Chạy script:

```bash
python DownloadVideo.py
```

**Cấu hình trong file:**
| Tham số | Mô tả | Giá trị mặc định |
|---------|-------|------------------|
| `folder_path` | Thư mục lưu video | `VIDEOGOC` |
| `cookies_file` | File cookie Facebook | `facebook_cookies.txt` |
| `max_links` | Số link tối đa xử lý | `40` |
| `unwanted_phrases` | Cụm từ cần xóa khỏi tên | `['bác sĩ hải', ...]` |
| `replace_dict` | Thay thế cụm từ trong tên | `{'dược sĩ oanh': 'BS Hội'}` |

---

### 📝 Bước 2: Tạo danh sách tên video (`LayTen.py`)

Script sẽ quét thư mục `VIDEOGOC` và tạo file Excel chứa danh sách video:

```bash
python LayTen.py
```

**Output:** File `danhsach_video.xlsx` với các cột:
- `STT` - Số thứ tự
- `Tên video` - Tên file gốc
- `Tên Viết lại` - Cột trống để nhập tên mới

---

### ✏️ Bước 3: Đổi tên video (`DoiTen.py`)

1. Mở file `danhsach_video.xlsx`
2. Nhập tên mới vào cột **"Tên Viết lại"**
3. Lưu file Excel
4. Chạy script:

```bash
python DoiTen.py
```

> ⚠️ Script sẽ tự động thêm đuôi `.mp4` nếu thiếu

---

### 🎨 Bước 4: Thêm logo và nhạc nền (`LogoOverlayApp.py`)

Đây là script chính để xử lý video:

```bash
python LogoOverlayApp.py
```

**Quy trình:**
1. Cửa sổ GUI hiện lên để chọn vị trí logo trên video
2. Kéo thả để di chuyển logo
3. Cuộn chuột để phóng to/thu nhỏ logo
4. Nhấn **OK** để bắt đầu xử lý tất cả video

**Cấu hình trong file:**

| Tham số | Mô tả | Giá trị mặc định |
|---------|-------|------------------|
| `TRIM_ENABLE` | Bật/tắt cắt video | `True` |
| `TRIM_SECONDS` | Số giây cắt ở cuối | `4` |
| `BGM_ENABLE` | Bật/tắt nhạc nền | `True` |
| `BGM_FOLDER` | Thư mục nhạc nền | `D:\Python\LOGO\BGM` |
| `BGM_MODE` | Chế độ audio | `"replace"` hoặc `"mix"` |
| `BGM_VOLUME` | Âm lượng nhạc nền (0.0-1.0) | `0.9` |
| `VIDEO_VOLUME` | Âm lượng video gốc (khi mix) | `1.0` |

**Thư mục input/output:**
- Input: `VIDEOGOC/` - Video gốc
- Output: `VIDEOLOGO/` - Video đã xử lý
- Logo: `logo/` - Chứa các file logo (.png, .jpg)
- BGM: `BGM/` - Chứa nhạc nền (.mp3, .wav, .m4a, .mp4)

---

## 🔧 Tính năng nổi bật

- ✅ **Tải video** từ Facebook, YouTube với cookie xác thực
- ✅ **Tự động làm sạch tên** file (loại bỏ views, reactions, hashtag)
- ✅ **Đổi tên hàng loạt** theo file Excel
- ✅ **Thêm logo** với giao diện kéo thả trực quan
- ✅ **Logo ngẫu nhiên** - mỗi video có thể dùng logo khác nhau
- ✅ **Thêm nhạc nền** ngẫu nhiên từ thư mục BGM
- ✅ **Cắt video tự động** (loại bỏ phần outro)
- ✅ **GPU rendering** với NVENC (nếu có GPU NVIDIA)
- ✅ **Fallback CPU** nếu GPU không khả dụng

---

## ⚠️ Lưu ý quan trọng

1. **Cookie Facebook**: Để tải video từ Facebook, bạn cần export cookie bằng extension như [Get cookies.txt](https://chrome.google.com/webstore/detail/get-cookiestxt/bgaddhkoddajcdgocldbbfleckgcbcid)

2. **FFmpeg**: Đảm bảo FFmpeg đã được cài đặt và thêm vào PATH. Kiểm tra bằng:
   ```bash
   ffmpeg -version
   ```

3. **Định dạng logo**: Khuyến nghị dùng file PNG với nền trong suốt (transparent)

4. **Video lỗi**: Nếu có link tải lỗi, chúng sẽ được lưu vào file `danhsachloi.txt`. Sử dụng `logoOverlaymode2App.py` để tải lại.

---

## 📞 Workflow hoàn chỉnh

```mermaid
graph LR
    A[Tạo danhsach.txt] --> B[DownloadVideo.py]
    B --> C[LayTen.py]
    C --> D[Chỉnh sửa Excel]
    D --> E[DoiTen.py]
    E --> F[LogoOverlayApp.py]
    F --> G[Video hoàn thành]
```

**Quy trình chi tiết:**
1. 📝 Thêm link video vào `danhsach.txt`
2. 🔽 Chạy `DownloadVideo.py` để tải video
3. 📋 Chạy `LayTen.py` để tạo file Excel
4. ✏️ Chỉnh sửa tên trong file Excel
5. 📁 Chạy `DoiTen.py` để đổi tên video
6. 🎬 Chạy `LogoOverlayApp.py` để thêm logo + BGM
7. ✅ Video hoàn thành trong thư mục `VIDEOLOGO/`

---

## 🛠️ Xử lý sự cố

| Vấn đề | Giải pháp |
|--------|-----------|
| Lỗi tải video Facebook | Kiểm tra cookie còn hiệu lực, export lại nếu cần |
| Lỗi "FFmpeg not found" | Cài FFmpeg và thêm vào PATH |
| GPU render lỗi | Script tự động fallback sang CPU |
| Logo không hiển thị | Kiểm tra file logo có tồn tại và đúng định dạng |

---

## 📜 License

Dự án này được phát triển cho mục đích cá nhân.
