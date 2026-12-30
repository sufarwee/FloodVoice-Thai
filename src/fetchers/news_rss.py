# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps — https://github.com/sufarwee — sufarwee@gmail.com
"""RSS ของสำนักข่าว (robots.txt อนุญาต ตรวจเมื่อ 27 ธ.ค. 2026) ใช้ในการสแกนอัตโนมัติได้"""
import html
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import List

import requests

from config import USER_AGENT
from .base import BaseFetcher, SocialFeedItem

FEEDS = {
    "Thai PBS": ["https://news.thaipbs.or.th/rss/news"],
    "ข่าวสด": ["https://www.khaosod.co.th/feed", "https://www.khaosod.co.th/around-thailand/feed"],
    "มติชน": ["https://www.matichon.co.th/feed"],
    "ประชาชาติ": ["https://www.prachachat.net/feed"],
    "เชียงใหม่นิวส์": ["https://www.chiangmainews.co.th/feed"],
    "ประชาไท": ["https://prachatai.com/rss.xml"],
    "Bangkok Post": ["https://www.bangkokpost.com/rss/data/topstories.xml",
                     "https://www.bangkokpost.com/rss/data/thailand.xml"],
}
CACHE_SECONDS = 300

def plain_text(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())

def parse_feed(xml_bytes: bytes, source: str) -> List[SocialFeedItem]:
    try:
        root = ET.fromstring(xml_bytes.strip())
    except ET.ParseError as e:
        print(f"{source}: อ่าน RSS ไม่ได้ ({e})")
        return []
    items = []
    for node in root.findall(".//item"):
        title, link = plain_text(node.findtext("title")), (node.findtext("link") or "").strip()
        if not title or not link.startswith(("http://", "https://")):
            continue
        try:
            published = parsedate_to_datetime(node.findtext("pubDate")).isoformat()
        except (TypeError, ValueError):
            published = None
        summary = plain_text(node.findtext("description"))[:500]
        items.append(SocialFeedItem(platform=source, url=link, title=title,
                                    caption=f"{title} {summary}".strip(), published_at=published, text_only=True))
    return items

class NewsRssFetcher(BaseFetcher):
    def __init__(self):
        self._cache, self._at = [], 0.0

    def search_by_keywords(self, keywords: List[str], max_results: int = 0) -> List[SocialFeedItem]:
        """คืนข่าวล่าสุดทั้งหมด การคัดคำของหัวข้อทำที่ topics.collect"""
        if time.time() - self._at > CACHE_SECONDS:
            items = []
            for source, urls in FEEDS.items():
                for url in urls:
                    try:
                        res = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
                        res.raise_for_status()
                        items.extend(parse_feed(res.content, source))
                    except requests.RequestException as e:
                        print(f"{source} RSS error: {e}")
            self._cache, self._at = items, time.time()
        return list(self._cache)
