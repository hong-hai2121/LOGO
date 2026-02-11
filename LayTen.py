import os
import pandas as pd

# Thư mục chứa video
folder_path = 'VIDEOGOC'

# Lấy danh sách file .mp4 trong thư mục
video_files = [f for f in os.listdir(folder_path) if f.lower().endswith('.mp4')]

# Tạo DataFrame
df = pd.DataFrame({
    'STT': range(1, len(video_files) + 1),
    'Tên video': video_files,
    'Tên Viết lại': [''] * len(video_files)
})

# Ghi ra file Excel
output_file = 'danhsach_video.xlsx'
df.to_excel(output_file, index=False)

print(f"✅ Đã lưu danh sách {len(video_files)} video vào file {output_file}")
