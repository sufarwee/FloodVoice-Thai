from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Optional, List
from abc import ABC, abstractmethod

@dataclass
class SocialFeedItem:
    platform: str                  # 'YouTube', 'TikTok', 'Facebook', 'Instagram'
    url: str                       # ลิงก์ตรงของโพสต์หรือวิดีโอ
    title: str                     # ชื่อเรื่อง / หัวข้อ
    caption: str                   # ข้อความเนื้อหา
    is_live: bool = False          # ถ่ายทอดสดอยู่หรือไม่
    thumbnail_url: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[str] = None
    text_only: bool = False        # ข้อความอย่างเดียว ห้ามส่งลิงก์เข้าตัวดึงสื่อ

def utc_now() -> datetime:
    return datetime.now(timezone.utc)

def published_time(value) -> Optional[datetime]:
    """แปลงวันเผยแพร่จากทุกแหล่ง (ISO, YYYYMMDD, unix, แบบ RSS/X) คืน None ถ้าอ่านไม่ได้"""
    text = str(value or "").strip()
    if not text:
        return None
    parsers = [lambda t: datetime.strptime(t, "%Y%m%d")] if len(text) == 8 else [
        lambda t: datetime.fromtimestamp(int(t), timezone.utc),
        lambda t: datetime.fromisoformat(t.replace("Z", "+00:00")),
        lambda t: datetime.strptime(t, "%a %b %d %H:%M:%S %z %Y"),
        parsedate_to_datetime,
    ]
    for parse in parsers:
        try:
            result = parse(text)
            return result if result.tzinfo else result.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    return None

def is_recent(published, days: int, now: datetime = None) -> bool:
    """ไม่มีวันที่ = ไม่นับว่าเป็นของปัจจุบัน"""
    when = published_time(published)
    now = now or utc_now()
    return when is not None and now - timedelta(days=days) <= when <= now + timedelta(days=1)

class BaseFetcher(ABC):
    @abstractmethod
    def search_by_keywords(self, keywords: List[str], max_results: int = 5) -> List[SocialFeedItem]:
        """ค้นหาโพสต์และคลิปวิดีโอตามรายการ Keywords"""
        pass
