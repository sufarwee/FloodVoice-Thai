import os
import json
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


BASE_DIR = Path(__file__).resolve().parent

# --- AI & Transcription Configuration ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
DEFAULT_AI_PROVIDER = os.getenv("DEFAULT_AI_PROVIDER", "gemini").strip().lower()

def _on(name: str) -> bool:
    return os.getenv(name, "false").strip().lower() in ("true", "1", "yes")

# ส่งข้อความ/เสียง/ภาพไป Gemini/OpenAI หรือไม่ (ค่าเริ่มต้น: ไม่ส่ง วิเคราะห์ในเครื่อง)
ALLOW_CLOUD_AI = _on("ALLOW_CLOUD_AI")

# Whisper Mode: "api" (OpenAI Whisper API) หรือ "local" (Mac / Local Faster-Whisper ฟรีในเครื่อง)
WHISPER_MODE = os.getenv("WHISPER_MODE", "api").strip().lower()
LOCAL_WHISPER_MODEL = os.getenv("LOCAL_WHISPER_MODEL", "base").strip().lower()


# --- Database & Storage ---
SQLITE_DB_PATH = Path(os.getenv("SQLITE_DB_PATH") or BASE_DIR / "database" / "floodvoice.db")

# --- Exporters ---
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "").strip()
GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service_account.json").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
LINE_TO_ID = os.getenv("LINE_TO_ID", "").strip()
OBSIDIAN_EXPORT_DIR = Path(os.getenv("OBSIDIAN_EXPORT_DIR", "./obsidian_vault"))

# --- เว็บแอพ ---
STAFF_KEY = os.getenv("STAFF_KEY", "").strip()
BASE_URL = os.getenv("BASE_URL", "").strip().rstrip("/")
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT") or 587)
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()

# --- Scraping & Platform APIs ---
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()
APIFY_TOKEN = os.getenv("APIFY_TOKEN", "").strip()
USER_AGENT = "FloodVoice/2.0"  # ห้ามใส่ชื่อหรืออีเมล
# robots.txt ของ Google News ไม่อนุญาตบอต จึงปิดในการสแกนอัตโนมัติเป็นค่าเริ่มต้น
GOOGLE_NEWS_AUTOSCAN = _on("GOOGLE_NEWS_AUTOSCAN")
# ข้อกำหนดของ YouTube ไม่อนุญาตให้ดาวน์โหลดโดยไม่ได้รับอนุญาต จึงปิดไว้
YOUTUBE_DOWNLOAD_MEDIA = _on("YOUTUBE_DOWNLOAD_MEDIA")

# --- Load Keywords ---
KEYWORDS_FILE = BASE_DIR / "keywords.json"

def load_keywords_config() -> dict:
    if KEYWORDS_FILE.exists():
        try:
            with open(KEYWORDS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Failed to parse keywords.json ({e}), using default fallback.")
    return {
        "monitored_provinces": ["ปราจีนบุรี", "เชียงราย", "กรุงเทพมหานคร"],
        "search_keywords": ["น้ำท่วม", "ช่วยเหลือน้ำท่วม", "น้ำท่วมด่วน"],
        "target_facebook_pages": [],
        "water_level_indicators": {}
    }

KEYWORDS_CONFIG = load_keywords_config()
