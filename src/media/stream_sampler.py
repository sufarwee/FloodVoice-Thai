import os
import sys
import signal
import shutil
import time
import tempfile
import subprocess
from pathlib import Path
from typing import Optional, List, Tuple

class StreamSampler:
    """
    จัดการสกัดแทร็กเสียงและจับภาพคีย์เฟรมจากวิดีโอหรือ Live Stream ด้วย yt-dlp และ ffmpeg
    """

    @staticmethod
    def extract_audio_and_frames(
        media_url: str,
        output_dir: str,
        max_duration_seconds: int = 180,
        extract_frames: bool = True
    ) -> Tuple[Optional[str], List[str]]:
        """
        ดาวน์โหลดเฉพาะส่วนเสียงและภาพเฟรมตัวอย่างจาก URL
        คืนค่า: (audio_path, list_of_frame_paths)
        """
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        audio_output = os.path.join(output_dir, "audio.mp3")
        frame_paths = []

        # รัน yt-dlp เป็น subprocess เพื่อให้ timeout หยุดได้จริง รวมถึง ffmpeg ลูกของมัน
        # --download-sections ตัดเวลาตั้งแต่ตอนดาวน์โหลด (Live ไม่โหลดค้างจนจบ)
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--ignore-config", "--no-playlist", "--quiet", "--no-warnings",
            "--format", "bestaudio/best",
            "--download-sections", f"*0-{max_duration_seconds}",
            "--extract-audio", "--audio-format", "mp3", "--audio-quality", "128K",
            "--output", os.path.join(os.path.abspath(output_dir), "temp_stream.%(ext)s"),
            "--user-agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "--print", "thumbnail", "--no-simulate",
            "--", media_url,  # "--" กันไม่ให้ URL ถูกอ่านเป็น option
        ]

        try:
            # เผื่อ Live ที่โหลดได้แค่ความเร็วจริง บวกเวลาเริ่มต้นและแปลงไฟล์
            # ล้มเหลวเร็ว (ไม่ใช่ timeout) มักเป็นการปฏิเสธชั่วคราวจากต้นทาง ลองซ้ำ 1 ครั้ง
            for attempt in (1, 2):
                started = time.time()
                returncode, output = StreamSampler._run_with_timeout(
                    cmd, max_duration_seconds * 2 + 60, output_dir
                )
                if returncode <= 0 or time.time() - started > 60:
                    break

            temp_audio = os.path.join(output_dir, "temp_stream.mp3")
            if returncode == 0 and os.path.exists(temp_audio):
                os.rename(temp_audio, audio_output)
            else:
                audio_output = None
                print(f"Error extracting media from {media_url}: yt-dlp exit code {returncode}")

            # ดึง thumbnail ของคลิปเป็นเฟรมแรก
            thumb_url = output.strip()
            if thumb_url.startswith(("http://", "https://")) and extract_frames:
                thumb_path = os.path.join(output_dir, "thumbnail.jpg")
                try:
                    import requests
                    r = requests.get(thumb_url, timeout=10)
                    if r.status_code == 200:
                        with open(thumb_path, "wb") as f:
                            f.write(r.content)
                        frame_paths.append(thumb_path)
                except Exception as te:
                    print(f"Failed to fetch thumbnail: {te}")

        except Exception as e:
            print(f"Error extracting media from {media_url}: {e}")
            audio_output = None

        return audio_output, frame_paths

    @staticmethod
    def _run_with_timeout(cmd: List[str], timeout: float, cwd: str) -> Tuple[int, str]:
        """รันคำสั่งใน process group ใหม่ ถ้าเกินเวลาหรือถูกขัดจังหวะให้ฆ่าทั้งกลุ่ม"""
        proc = subprocess.Popen(
            cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            text=True, start_new_session=True
        )
        try:
            try:
                output, _ = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                print(f"yt-dlp เกินเวลา {timeout} วินาที หยุดการดาวน์โหลด")
                os.killpg(proc.pid, signal.SIGKILL)
                output, _ = proc.communicate()
            return proc.returncode, output
        finally:
            if proc.poll() is None:  # เช่นกด Ctrl+C: กลุ่มใหม่ไม่ได้รับสัญญาณเอง
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()

    @staticmethod
    def cleanup_directory(directory_path: str):
        """ลบไฟล์และไดเรกทอรีชั่วคราว"""
        try:
            if os.path.exists(directory_path):
                shutil.rmtree(directory_path)
        except Exception as e:
            print(f"Cleanup error: {e}")
