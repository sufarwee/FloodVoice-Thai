# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps — https://github.com/sufarwee — sufarwee@gmail.com
"""ค้นโพสต์สาธารณะผ่าน Google News RSS (ฟรี ไม่ใช้ key ไม่ใช่ API ทางการ)"""
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import List

import requests

from config import USER_AGENT
from .base import BaseFetcher, SocialFeedItem, is_recent

RSS_URL = "https://news.google.com/rss/search"
PLATFORMS = {"facebook.com": "Facebook", "instagram.com": "Instagram", "tiktok.com": "TikTok",
             "x.com": "Twitter/X", "line.me": "LINE", "youtube.com": "YouTube",
             "pantip.com": "Pantip", "jobthai.com": "JobThai"}
MIN_GAP_SECONDS = 2.5
KEYWORDS_PER_REQUEST = 8
MAX_INTITLE = 4  # ลองแล้ว: 5 คำขึ้นไป Google ไม่สนใจ when: แล้วคืนโพสต์เก่าเป็นส่วนใหญ่

def build_queries(keywords: List[str], must_include: List[str], site: str, days: int) -> List[str]:
    """รวมคำค้นด้วย OR ให้เหลือคำขอน้อยที่สุด และใช้ intitle: กับคำที่ต้องมี"""
    must = [f"intitle:{w}" for w in must_include[:MAX_INTITLE]]
    anchor = f"({' OR '.join(must)})" if len(must) > 1 else "".join(must)
    lowered = {w.lower() for w in must_include[:MAX_INTITLE]}
    terms = []
    for kw in keywords:
        rest = " ".join(t for t in kw.split() if t.lower() not in lowered)
        if not rest:  # คำค้นเท่ากับคำที่ต้องมี: ไม่ต้องบีบผลด้วยคำอื่น
            terms = []
            break
        terms.append(f"({rest})" if " " in rest else rest)
    groups = [terms[i:i + KEYWORDS_PER_REQUEST] for i in range(0, len(terms), KEYWORDS_PER_REQUEST)] or [[]]
    queries = []
    for group in groups:
        words = f"({' OR '.join(group)})" if len(group) > 1 else "".join(group)
        queries.append(" ".join(p for p in (anchor, words, f"site:{site}" if site else "", f"when:{days}d") if p))
    return queries

def parse_rss(xml_bytes: bytes, platform: str) -> List[SocialFeedItem]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        print(f"Google News: อ่าน XML ไม่ได้ ({e})")
        return []
    items = []
    for node in root.findall("./channel/item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        source = (node.findtext("source") or "").strip()
        if source and title.endswith(f" - {source}"):
            title = title[:-len(source) - 3].strip()
        if not title or not link.startswith(("http://", "https://")):
            continue
        try:
            published = parsedate_to_datetime(node.findtext("pubDate")).isoformat()
        except (TypeError, ValueError):
            published = None
        items.append(SocialFeedItem(platform=platform or source, url=link, title=title, caption=title,
                                    author=source, published_at=published, text_only=True))
    return items

class GoogleNewsFetcher(BaseFetcher):
    def __init__(self):
        self._last_request = 0.0
        self._blocked_until = 0.0
        self._backoff = 60

    def search_by_keywords(self, keywords: List[str], max_results: int = 100,
                           must_include: List[str] = (), site: str = "", days: int = 7) -> List[SocialFeedItem]:
        results: List[SocialFeedItem] = []
        for query in build_queries(keywords, list(must_include), site, days):
            if time.time() < self._blocked_until:
                print(f"Google News: ถูกจำกัดอยู่ ข้าม {site or 'ทุกเว็บ'} รอบนี้")
                break
            time.sleep(max(0.0, MIN_GAP_SECONDS - (time.time() - self._last_request)))
            self._last_request = time.time()
            try:
                res = requests.get(RSS_URL, params={"q": query, "hl": "th", "gl": "TH", "ceid": "TH:th"},
                                   headers={"User-Agent": USER_AGENT}, timeout=30)
                if res.status_code in (429, 503):
                    self._blocked_until = time.time() + self._backoff
                    print(f"Google News: HTTP {res.status_code} หยุดรอบนี้ รอ {self._backoff} วินาที")
                    self._backoff = min(self._backoff * 2, 3600)
                    break
                res.raise_for_status()
                self._backoff = 60
                # when: ของ Google ไม่รับประกันวันเผยแพร่ จึงคัดซ้ำด้วยวันของรายการเอง
                items = parse_rss(res.content, PLATFORMS.get(site, ""))
                results.extend([i for i in items if is_recent(i.published_at, days)][:max_results])
            except requests.RequestException as e:
                print(f"Google News fetch error: {e}")
        return results
