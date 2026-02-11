import os
import shutil
import yt_dlp
import re
import unicodedata

# ======================= CAU HINH =========================
folder_path = 'VIDEOGOC'
cookies_file = 'facebook_cookies.txt'
max_links = 40
unwanted_phrases = ['bác sĩ hải', 'trần thị b']
replace_dict = {
    'dược sĩ oanh': 'BS Hội',
    'dược sĩ oanh': 'BS Hội',  # ban co dau to hop
}

# Toi uu retry/timeout cho ket noi khong on dinh
retry_count = 5
fragment_retry_count = 5
socket_timeout_seconds = 30
# =========================================================


def clean_title(raw_title: str, unwanted_phrases=None, replace_map=None) -> str:
    if unwanted_phrases is None:
        unwanted_phrases = []
    if replace_map is None:
        replace_map = {}

    # 1. Xoa phan "views", "reactions", hashtag
    cleaned = re.sub(r'^.*?views', '', raw_title, flags=re.IGNORECASE)
    cleaned = re.sub(r'^.*?reactions?', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'#.*$', '', cleaned)

    # 2. Loai bo ky tu khong hop le trong ten file
    cleaned = re.sub(r'[\\/*?:"<>|]', '', cleaned).strip()

    # 3. Chuan hoa Unicode
    cleaned = unicodedata.normalize('NFKC', cleaned)

    # 4. Neu cum tu o cuoi -> xoa, neu khong -> thay the
    for key, value in replace_map.items():
        key_norm = unicodedata.normalize('NFKC', key)

        pattern_end = re.compile(rf'(?i)\b{re.escape(key_norm)}\s*[?.!"]*$', flags=re.IGNORECASE)
        if pattern_end.search(cleaned):
            cleaned = pattern_end.sub('', cleaned).strip()
        else:
            pattern_any = re.compile(rf'(?i)\b{re.escape(key_norm)}\b', flags=re.IGNORECASE)
            cleaned = pattern_any.sub(value, cleaned)

    # 5. Loai bo cum tu khong mong muon o cuoi
    cleaned_lower = cleaned.lower()
    for phrase in unwanted_phrases:
        if cleaned_lower.endswith(phrase):
            cleaned = cleaned[:-(len(phrase))].strip()
            break

    return cleaned


def clean_output_folder() -> None:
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

    print('✅ Đã dọn thư mục VIDEOGOC.')


def load_links(path='danhsach.txt'):
    with open(path, 'r', encoding='utf-8') as f:
        links = [line.strip() for line in f if line.strip()]
    return links[:max_links]


def build_network_opts() -> dict:
    return {
        'retries': retry_count,
        'fragment_retries': fragment_retry_count,
        'socket_timeout': socket_timeout_seconds,
    }


def main() -> None:
    # ======================= DON THU MUC =======================
    clean_output_folder()

    # ======================= XU LY LINK ========================
    links = load_links('danhsach.txt')
    network_opts = build_network_opts()

    for idx, link in enumerate(links, start=1):
        try:
            print(f'\n🎯 Đang xử lý link {idx}: {link}')

            # Buoc 1: Lay thong tin video
            info_opts = {
                'cookies': cookies_file,
                'quiet': True,
                'noplaylist': True,
                **network_opts,
            }

            with yt_dlp.YoutubeDL(info_opts) as ydl:
                info = ydl.extract_info(link, download=False)

            # Buoc 2: Lam sach tieu de
            title = info.get('title', f'video_{idx:03d}')
            safe_title = clean_title(title, unwanted_phrases, replace_dict)
            print(f'📁 Tên file sạch: {safe_title}')

            # Buoc 3: Tai video
            # Bo FFmpegVideoConvertor de tranh encode lai, chi merge/remux sang mp4.
            ydl_opts = {
                'cookies': cookies_file,
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best',
                'merge_output_format': 'mp4',
                'outtmpl': os.path.join(folder_path, f'{safe_title}.%(ext)s'),
                'quiet': False,
                'noplaylist': True,
                **network_opts,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([link])
                print(f'✅ Đã tải xong: {safe_title}.mp4')

        except Exception as e:
            print(f'❌ Lỗi với {link}: {e}')
            with open('danhsachloi.txt', 'a', encoding='utf-8') as err:
                err.write(link + '\n')


if __name__ == '__main__':
    main()