import os
import subprocess

SOURCE_FOLDER = r"D:\Ramadan\organized"

def convert_webm_to_mp3(folder):
    converted_count = 0

    for root, dirs, files in os.walk(folder):
        for file in files:
            if file.lower().endswith(".webm"):
                webm_path = os.path.join(root, file)
                mp3_path = os.path.splitext(webm_path)[0] + ".mp3"

                # لو mp3 موجود بالفعل → تجاهل
                if os.path.exists(mp3_path):
                    print(f"Already exists, skipped: {mp3_path}")
                    continue

                print(f"Converting: {file}")

                command = [
                    "ffmpeg",
                    "-i", webm_path,
                    "-vn",                  # بدون فيديو
                    "-ab", "320k",          # جودة 320 kbps
                    "-ar", "44100",         # Sample rate
                    "-y",                   # استبدال لو موجود
                    mp3_path
                ]

                try:
                    subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    converted_count += 1
                except Exception as e:
                    print(f"Error converting {file}: {e}")

    print("\n========== DONE ==========")
    print(f"Total converted files: {converted_count}")

convert_webm_to_mp3(SOURCE_FOLDER)
