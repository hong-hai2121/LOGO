import os
import re
import pandas as pd

def sanitize_filename(filename):
    # Loại bỏ các ký tự không hợp lệ trong tên file Windows
    pattern = r'[<>:"/\\|?*]'
    return re.sub(pattern, '', filename)

# 1. Đường dẫn tới file Excel và các thư mục chứa video
excel_path = 'danhsach_video.xlsx'      # <-- Thay bằng tên/đường dẫn thực tế nếu cần

# Danh sách các thư mục cần đổi tên video
video_folders = [
    r'VIDEOGOC',       # Thư mục chứa video gốc
    r'VIDEOLOGO',      # Thư mục chứa video đã có logo
    r'logo video'      # Thư mục chứa logo video
]

# 2. Đọc file Excel vào DataFrame
#    Chúng ta giả sử file Excel có sheet đầu tiên chứa cột "Tên video" và "Tên Viết lại"
df = pd.read_excel(excel_path)

# 3. Xây dựng dictionary: {tên_file_gốc: tên_file_mới}
#    Giả sử trong Excel, cột B = "Tên video", cột C = "Tên Viết lại"
mapping = {}
for idx, row in df.iterrows():
    # Lấy và chuẩn hóa tên gốc
    original_name_raw = row['Tên video']
    if pd.isna(original_name_raw):
        continue  # Bỏ qua nếu tên gốc là NaN

    original_name = str(original_name_raw).strip()
    if not original_name.lower().endswith('.mp4'):
        original_name += '.mp4'

    # Lấy tên mới gốc
    new_name_raw = row['Tên Viết lại']
    if pd.isna(new_name_raw) or str(new_name_raw).strip() == "":
        continue  # Bỏ qua nếu tên viết lại trống hoặc NaN

    # Làm sạch tên mới
    new_name = sanitize_filename(str(new_name_raw).strip())
    if not new_name.lower().endswith('.mp4'):
        new_name += '.mp4'

    mapping[original_name] = new_name

# 4. Duyệt qua tất cả các thư mục và đổi tên file
#    Lấy danh sách mọi file có extension video phổ biến
video_extensions = ('.mp4', '.avi', '.mov', '.mkv')

total_renamed = 0

# Duyệt qua từng thư mục
for video_folder in video_folders:
    # Kiểm tra xem folder có tồn tại không
    if not os.path.isdir(video_folder):
        print(f"⚠️  Thư mục '{video_folder}' không tồn tại. Bỏ qua...")
        continue
    
    print(f"\n📁 Đang xử lý thư mục: {video_folder}")
    print("=" * 60)
    
    renamed_count = 0
    
    # Duyệt các file trong thư mục
    for filename in os.listdir(video_folder):
        # Nếu file có phần mở rộng phù hợp
        if not filename.lower().endswith(video_extensions):
            continue

        # Nếu tên file (filename) trùng với key trong mapping
        if filename in mapping:
            src_path = os.path.join(video_folder, filename)
            dst_path = os.path.join(video_folder, mapping[filename])

            # Trước khi rename, kiểm tra tên đích có tồn tại và có khác biệt thực sự không
            if os.path.exists(dst_path) and filename.lower() != mapping[filename].lower():
                print(f"⚠️   File đích '{mapping[filename]}' đã tồn tại. Bỏ qua đổi tên '{filename}'.")
                continue

            # Thực hiện đổi tên
            try:
                if filename.lower() == mapping[filename].lower():
                    # Nếu chỉ khác chữ hoa/thường, dùng file tạm
                    temp_path = os.path.join(video_folder, f"__tmp_{filename}")
                    os.rename(src_path, temp_path)
                    os.rename(temp_path, dst_path)
                else:
                    os.rename(src_path, dst_path)

                print(f"✅ Đã đổi tên '{filename}'  →  '{mapping[filename]}'")
                renamed_count += 1
                total_renamed += 1
            except Exception as e:
                print(f"❌ Lỗi khi đổi tên '{filename}': {e}")
        else:
            # Nếu không tìm thấy trong mapping thì in ra thông báo (tùy chọn)
            print(f"ℹ️   '{filename}' không có trong danh sách mapping, giữ nguyên tên.")
    
    print(f"📊 Thư mục '{video_folder}': {renamed_count} file đã được đổi tên.")

print(f"\n{'='*60}")
print(f"🎉 HOÀN TẤT TOÀN BỘ: {total_renamed} file đã được đổi tên trên tất cả thư mục.") 
