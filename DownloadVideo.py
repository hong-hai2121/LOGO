import os
import shutil
import yt_dlp
import re
import unicodedata

# ======================= CẤU HÌNH =========================
folder_path = 'VIDEOGOC'
cookies_file = 'facebook_cookies.txt'
max_links = 40
unwanted_phrases = ['bác sĩ hải', 'trần thị b']
replace_dict = {
    'dược sĩ oanh': 'BS Hội',
    'dược sĩ oanh': 'BS Hội'  # bản có dấu tổ hợp
}
# =========================================================

def clean_title(raw_title: str,
                unwanted_phrases=None,
                replace_map=None) -> str:
    import unicodedata

    if unwanted_phrases is None:
        unwanted_phrases = []
    if replace_map is None:
        replace_map = {}

    # 1. Xóa phần "views", "reactions", hashtag
    cleaned = re.sub(r'^.*?views', '', raw_title, flags=re.IGNORECASE)
    cleaned = re.sub(r'^.*?reactions?', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'#.*$', '', cleaned)

    # 2. Loại bỏ ký tự không hợp lệ trong tên file
    cleaned = re.sub(r'[\\/*?:"<>|]', '', cleaned).strip()

    # 3. Chuẩn hóa Unicode
    cleaned = unicodedata.normalize("NFKC", cleaned)

    # 4. Xử lý theo yêu cầu: nếu cụm từ nằm ở cuối → xoá, nếu không → thay thế
    for key, value in replace_map.items():
        # Normalize key để so khớp
        key_norm = unicodedata.normalize("NFKC", key)

        # 1. Nếu cụm từ nằm chính xác ở cuối → xóa
        pattern_end = re.compile(rf'(?i)\b{re.escape(key_norm)}\s*[?.!"]*$', flags=re.IGNORECASE)
        if pattern_end.search(cleaned):
            cleaned = pattern_end.sub('', cleaned).strip()
        else:
            # 2. Nếu không ở cuối → thay thế bằng giá trị
            pattern_any = re.compile(rf'(?i)\b{re.escape(key_norm)}\b', flags=re.IGNORECASE)
            cleaned = pattern_any.sub(value, cleaned)

    # 5. Loại bỏ cụm từ không mong muốn ở cuối nếu còn sót
    cleaned_lower = cleaned.lower()
    for phrase in unwanted_phrases:
        if cleaned_lower.endswith(phrase):
            cleaned = cleaned[:-(len(phrase))].strip()
            break

    return cleaned

# ======================= DỌN THƯ MỤC =======================
if os.path.exists('danhsachloi.txt'):
    os.remove('danhsachloi.txt')

if os.path.exists(folder_path):
    for f in os.listdir(folder_path):
        fp = os.path.join(folder_path, f)
        if os.path.isfile(fp):
            os.remove(fp)
        elif os.path.isdir(fp):
            shutil.rmtree(fp)
else:
    os.makedirs(folder_path)

print("✅ Đã dọn thư mục VIDEOGOC.")

# ======================= XỬ LÝ LINK ========================
with open('danhsach.txt', 'r', encoding='utf-8') as f:
    links = [line.strip() for line in f if line.strip()]
    links = links[:max_links]

for idx, link in enumerate(links, start=1):
    try:
        print(f"\n🎯 Đang xử lý link {idx}: {link}")

        # Bước 1: Lấy thông tin video
        info_opts = {
            'cookies': cookies_file,
            'quiet': True,
            'noplaylist': True,
        }

        with yt_dlp.YoutubeDL(info_opts) as ydl:
            info = ydl.extract_info(link, download=False)

        # Bước 2: Làm sạch tiêu đề
        title = info.get("title", f"video_{idx:03d}")
        safe_title = clean_title(title, unwanted_phrases, replace_dict)
        print(f"📁 Tên file sạch: {safe_title}")

        # Bước 3: Tải video
        ydl_opts = {
            'cookies': cookies_file,
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best',  # Chất lượng cao nhất   
            'merge_output_format': 'mp4',
            'outtmpl': os.path.join(folder_path, f'{safe_title}.%(ext)s'),
            'quiet': False,
            'noplaylist': True,
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }]
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([link])
            print(f"✅ Đã tải xong: {safe_title}.mp4")

    except Exception as e:
        print(f"❌ Lỗi với {link}: {e}")
        with open('danhsachloi.txt', 'a', encoding='utf-8') as err:
            err.write(link + '\n')
