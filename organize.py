import os
import shutil
from mutagen import File

SOURCE_FOLDER = r"D:\Ramadan"
SUPPORTED_EXTENSIONS = (".mp3", ".m4a", ".wav", ".webm")

def clean_name(name):
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, "")
    return name.strip()

def guess_artist_from_filename(filename):
    name = os.path.splitext(filename)[0]
    if "-" in name:
        possible_artist = name.split("-")[0]
        return possible_artist.strip()
    return None

def organize_music(folder):
    organized_folder = os.path.join(folder, "organized")
    os.makedirs(organized_folder, exist_ok=True)

    unclassified_folder = os.path.join(organized_folder, "Unclassified")
    os.makedirs(unclassified_folder, exist_ok=True)

    for root, dirs, files in os.walk(folder):
        if "organized" in root:
            continue

        for file in files:
            if file.lower().endswith(SUPPORTED_EXTENSIONS):
                file_path = os.path.join(root, file)
                artist = None

                # 1️⃣ حاول من الميتاداتا
                try:
                    audio = File(file_path, easy=True)
                    if audio and "artist" in audio:
                        artist = audio["artist"][0]
                except:
                    pass

                # 2️⃣ لو فشل → حاول من اسم الملف
                if not artist:
                    artist = guess_artist_from_filename(file)

                # 3️⃣ لو لسه مفيش
                if artist:
                    artist = clean_name(artist)
                    destination_folder = os.path.join(organized_folder, artist)
                else:
                    destination_folder = unclassified_folder

                os.makedirs(destination_folder, exist_ok=True)
                destination_path = os.path.join(destination_folder, file)

                if not os.path.exists(destination_path):
                    shutil.move(file_path, destination_path)
                    print(f"Moved: {file} → {destination_folder}")
                else:
                    print(f"Duplicate skipped: {file}")

    print("\n✅ Organization Complete!")

organize_music(SOURCE_FOLDER)
