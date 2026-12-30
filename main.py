import os
import sys
import time
import tempfile
import argparse
from datetime import datetime

from config import (
    GOOGLE_NEWS_AUTOSCAN,
    YOUTUBE_DOWNLOAD_MEDIA,
    KEYWORDS_CONFIG,
    DEFAULT_AI_PROVIDER
)
from database.local_store import LocalStore
from src.ai.analyzer import MultimodalAnalyzer
from src.media.stream_sampler import StreamSampler
from src.fetchers.base import is_recent
from src.fetchers.google_news import GoogleNewsFetcher
from src.fetchers.news_rss import NewsRssFetcher
from src.fetchers.youtube_live import YouTubeFetcher
from src.fetchers.tiktok_feed import TikTokFetcher
from src.fetchers.facebook_feed import FacebookFetcher
from src.fetchers.x_feed import TwitterFetcher
from src.fetchers.instagram_feed import InstagramFetcher
from src.exporters.gsheets import GoogleSheetsExporter
from src.exporters.obsidian import ObsidianExporter
from src.alerts import send_alerts
from src.hazards import HAZARDS, detect, label
from src.privacy import mask_phones

MAX_AUDIO_FAILURES = 3
_audio_failures = {}  # นับในหน่วยความจำ เริ่มใหม่เมื่อเปิดโปรแกรมใหม่

def _masked(data):
    if isinstance(data, dict):
        return {k: v if k == "source_url" else _masked(v) for k, v in data.items()}
    if isinstance(data, list):
        return [_masked(v) for v in data]
    return mask_phones(data) if isinstance(data, str) else data

def process_single_item(
    feed_item,
    analyzer: MultimodalAnalyzer,
    local_store: LocalStore,
    obsidian_exp: ObsidianExporter,
    gsheets_exp: GoogleSheetsExporter
):
    """ประมวลผลฟีด 1 รายการ: ดาวน์โหลดสตรีม/เสียง -> วิเคราะห์ AI -> บันทึกและแจ้งเตือน"""
    url = feed_item.url
    print(f"\n[{feed_item.platform}] กำลังประมวลผล: {url}")
    print(f"หัวข้อ/ข้อความ: {mask_phones(feed_item.title)[:80]}...")

    with tempfile.TemporaryDirectory() as temp_dir:
        audio_path = None
        frame_paths = []

        if not feed_item.text_only:
            # สกัดเสียงและภาพตัวอย่างจาก URL
            print("-> กำลังดึงแทร็กเสียงและภาพเฟรมตัวอย่างด้วย yt-dlp...")
            audio_path, frame_paths = StreamSampler.extract_audio_and_frames(
                media_url=url,
                output_dir=temp_dir,
                max_duration_seconds=120,
                extract_frames=True
            )

        combined_text = f"Title: {feed_item.title}\nCaption: {feed_item.caption}"
        if feed_item.is_live:
            combined_text += "\n[หมายเหตุ: รายการนี้กำลัง Live ถ่ายทอดสด]"

        print("-> กำลังประมวลผลและสกัดข้อมูลผู้ประสบภัย...")
        report = analyzer.analyze(
            text_content=combined_text,
            audio_path=audio_path,
            image_paths=frame_paths
        )

    # แปลงผลลัพธ์เป็น Dictionary สำหรับจัดเก็บ
    case_dict = report.model_dump(mode="json")
    case_dict["source_url"] = url
    case_dict["platform"] = feed_item.platform
    case_dict["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    case_dict["case_status"] = "OPEN"

    if report.is_distress:
        print(f"🚨 ตรวจพบเคสขอความช่วยเหลือ! ระดับความด่วน: [{report.urgency_level}]")
        print(f"   ชนิดภัย: {label(report.hazard_type.value)} | ระดับน้ำ: {report.water_level}")
        print(f"   พิกัด: จ.{report.location.province} อ.{report.location.district} ต.{report.location.subdistrict}")
        print(f"   ต้องการ: {', '.join(report.needs)}")

        # 1. บันทึกลง Local SQLite (นับว่าดูแล้วเมื่อบันทึกสำเร็จเท่านั้น)
        if not local_store.save_case(case_dict):
            print("⚠️ บันทึกเคสไม่สำเร็จ จะลองใหม่ในรอบถัดไป")
            return
        local_store.mark_url_seen(url, feed_item.platform)

        # เบอร์โทรต้นฉบับอยู่ใน SQLite เท่านั้น ส่งออกแบบปิดบัง
        case_dict = _masked(case_dict)

        # 2. ส่งออกลง Obsidian Markdown
        card_file = obsidian_exp.export_case_card(case_dict)
        print(f"   บันทึกลง Obsidian Card: {card_file}")

        # ข่าวและข้อความที่ยังไม่มีคนยืนยัน ไม่ส่งออกนอกเครื่องอัตโนมัติ ให้ทีมตรวจก่อน
        if feed_item.text_only:
            return

        # 3. ส่งออกลง Google Sheets (ถ้าตั้งค่าไว้)
        if gsheets_exp.sheet:
            if gsheets_exp.append_case(case_dict):
                print("   บันทึกลง Google Sheets เรียบร้อยแล้ว")

        # 4. ส่งแจ้งเตือนเข้ากลุ่มทีมกู้ภัย (Telegram และ LINE ตามที่ตั้งค่าไว้)
        for channel in send_alerts(case_dict):
            print(f"   ส่งแจ้งเตือนเข้า {channel} เรียบร้อยแล้ว")
    else:
        # Live ที่ดึงเสียงไม่ได้ อย่าเพิ่งนับว่าดูแล้ว (จำกัดครั้งกันลิงก์เสียวนไม่จบ)
        if feed_item.is_live and not feed_item.text_only and audio_path is None:
            _audio_failures[url] = _audio_failures.get(url, 0) + 1
            if _audio_failures[url] < MAX_AUDIO_FAILURES:
                print("⚠️ ดึงเสียง Live ไม่ได้ จะลองใหม่ในรอบถัดไป")
                return
        local_store.mark_url_seen(url, feed_item.platform)
        print("ℹ️ โพสต์/คลิปนี้ไม่มีสัญญาณขอความช่วยเหลือฉุกเฉิน (ข่าวทั่วไปหรือสถานการณ์ปกติ)")

def usable(item) -> bool:
    """เอาเฉพาะเรื่องภัยที่เพิ่งเผยแพร่ไม่เกิน 2 วัน หรือกำลังถ่ายทอดสด"""
    return (item.is_live or is_recent(item.published_at, 2)) and detect(f"{item.title} {item.caption}") != "other"

def search_once(query: str):
    """ค้นข่าวและโพสต์สาธารณะครั้งเดียว ไม่บันทึก ไม่ต้องมี key"""
    words = query.lower().split()
    items = [i for i in NewsRssFetcher().search_by_keywords([query]) if all(w in i.caption.lower() for w in words)]
    items += GoogleNewsFetcher().search_by_keywords([query], days=7)
    for item in items:
        print(f"[{item.platform}] {(item.published_at or '')[:10]} {mask_phones(item.title)[:100]}\n    {item.url}")
    print(f"\nพบ {len(items)} รายการ")

def run_scanner_loop(interval_minutes: int = 15):
    """รันสแกนตามช่วงเวลาแบบต่อเนื่อง"""
    analyzer = MultimodalAnalyzer()
    local_store = LocalStore()
    obsidian_exp = ObsidianExporter()
    gsheets_exp = GoogleSheetsExporter()

    news_fetcher = NewsRssFetcher()
    yt_fetcher = YouTubeFetcher(allow_ytdlp=False)  # สแกนอัตโนมัติใช้เฉพาะ API ทางการ
    tiktok_fetcher = TikTokFetcher()
    fb_fetcher = FacebookFetcher()
    twitter_fetcher = TwitterFetcher()
    ig_fetcher = InstagramFetcher()

    keywords = KEYWORDS_CONFIG.get("search_keywords") or [HAZARDS[h]["words"][0] for h in ("flood", "fire", "crash", "wave")]
    provinces = KEYWORDS_CONFIG.get("monitored_provinces", ["ปราจีนบุรี", "เชียงราย"])

    print("=================================================================")
    print("🌊 เริ่มต้นระบบ FloodVoice Scanner (Automated Social Media Monitor)")
    print(f"AI Provider: {DEFAULT_AI_PROVIDER}")
    print(f"จังหวัดที่เฝ้าระวัง: {', '.join(provinces[:5])}...")
    print("=================================================================\n")

    fetchers = [(yt_fetcher, 3), (twitter_fetcher, 3), (tiktok_fetcher, 2), (fb_fetcher, 2), (ig_fetcher, 2)]
    if GOOGLE_NEWS_AUTOSCAN:
        fetchers.append((GoogleNewsFetcher(), 20))

    def handle(items):
        for item in items:
            if local_store.is_url_seen(item.url) or not usable(item):
                continue
            if not YOUTUBE_DOWNLOAD_MEDIA and any(h in item.url for h in ("youtube.com/", "youtu.be/")):
                item.text_only = True
            try:
                process_single_item(item, analyzer, local_store, obsidian_exp, gsheets_exp)
            except Exception as e:  # รายการเดียวพังต้องไม่หยุดรอบสแกน
                print(f"⚠️ ประมวลผล {item.url} ไม่สำเร็จ: {type(e).__name__}: {mask_phones(str(e))}")

    # จับคู่ทุกจังหวัดกับทุกชนิดภัย แล้วหมุนไปรอบละ 6 คู่ จนครบทุกคู่
    queries = [[p, k] for k in keywords for p in provinces]
    position = 0

    while True:
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] เริ่มรอบการตรวจจับฟีดใหม่...")
        handle(news_fetcher.search_by_keywords([]))  # ข่าวจากสำนักข่าว 7 แห่ง ฟรี ไม่ต้องมี key
        for query_kws in (queries[(position + i) % len(queries)] for i in range(min(6, len(queries)))):
            print(f">> กำลังค้นหาคีย์เวิร์ด: {' '.join(query_kws)}")
            for fetcher, max_results in fetchers:
                handle(fetcher.search_by_keywords(query_kws, max_results=max_results))
        position += 6

        print(f"\nรอรอบถัดไปในอีก {interval_minutes} นาที...\n")
        time.sleep(interval_minutes * 60)

def main():
    parser = argparse.ArgumentParser(description="FloodVoice: แจ้งและติดตามเหตุภัยรอบตัว")
    parser.add_argument("--scan", action="store_true", help="เริ่มวนลูปสแกน Social Media อัตโนมัติ")
    parser.add_argument("--interval", type=int, default=15, help="ระยะเวลาห่างแต่ละรอบ (นาที)")
    parser.add_argument("--search", type=str, help="ค้นข่าวและโพสต์สาธารณะครั้งเดียว ไม่บันทึก")
    parser.add_argument("--test-url", type=str, help="ทดสอบประมวลผล URL วิดีโอ/Live โดยตรง 1 รายการ")
    parser.add_argument("--test-text", type=str, help="ทดสอบวิเคราะห์ข้อความโดยตรง")
    parser.add_argument("--list-cases", action="store_true", help="ดูรายการเคสที่บันทึกไว้ในฐานข้อมูล")

    parser.add_argument("--web", action="store_true", help="เปิดเว็บแอพ: เหตุรอบตัว แจ้งเหตุ และหน้าทีมกู้ภัย")
    parser.add_argument("--host", default="127.0.0.1", help="ใช้ 0.0.0.0 เมื่อต้องการให้เครื่องอื่นเข้าได้")
    parser.add_argument("--port", type=int, default=8000)

    args = parser.parse_args()

    if args.web:
        import uvicorn
        print(f"เปิดเว็บที่ http://localhost:{args.port}")
        uvicorn.run("src.web.app:app", host=args.host, port=args.port, log_level="warning")
        return

    if args.search:
        search_once(args.search)
        return

    analyzer = MultimodalAnalyzer()
    local_store = LocalStore()
    obsidian_exp = ObsidianExporter()
    gsheets_exp = GoogleSheetsExporter()

    if args.test_text:
        print("กำลังทดสอบวิเคราะห์ข้อความ:")
        print(f"Input: {args.test_text}\n")
        report = analyzer.analyze(args.test_text)
        print("ผลลัพธ์การคัดกรองข้อมูล:")
        print(report.model_dump_json(indent=2))

    elif args.test_url:
        from src.fetchers.base import SocialFeedItem
        item = SocialFeedItem(
            platform="CustomURL",
            url=args.test_url,
            title="ทดสอบผ่านคำสั่ง CLI",
            caption="ทดสอบ URL โดยตรง"
        )
        process_single_item(item, analyzer, local_store, obsidian_exp, gsheets_exp)

    elif args.list_cases:
        cases = local_store.get_all_cases()
        print(f"รายการเคสทั้งหมดที่บันทึกไว้ ({len(cases)} เคส):")
        for c in cases:
            print(f"- [{c['urgency_level']}] {label(c['hazard_type'])} | จ.{c['province']} อ.{c['district']} | ต้องการ: {', '.join(c['needs'])}")

    elif args.scan:
        run_scanner_loop(interval_minutes=args.interval)

    else:
        # Default run: แสดง Help และสถานะ
        parser.print_help()
        print("\nตัวอย่างการใช้งาน:")
        print("  python main.py --web                      # เปิดเว็บแอพ (ไม่ต้องมี API key)")
        print("  python main.py --scan                     # สั่งรันเฝ้าระวังอัตโนมัติ")
        print("  python main.py --test-text \"ช่วยด้วยครับ น้ำท่วมถึงอก ม.3 กบินทร์บุรี ติดอยู่ 4 คน ขอน้ำและเรือ\"")
        print("  python main.py --test-url https://www.youtube.com/watch?v=xxxx")

if __name__ == "__main__":
    main()
