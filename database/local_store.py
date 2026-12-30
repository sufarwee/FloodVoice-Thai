# Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
import math
import sqlite3
import json
import secrets
import time
from pathlib import Path
from typing import Optional, List, Dict, Any
from config import SQLITE_DB_PATH

from src.hazards import HAZARDS

# คอลัมน์ที่เพิ่มมาหลัง v1.3 ใช้ ALTER TABLE เพื่อให้ฐานข้อมูลเดิมของผู้ใช้อัปเกรดได้โดยข้อมูลไม่หาย
NEW_COLUMNS = {
    "hazard_type": "TEXT DEFAULT 'flood'",
    "lat": "REAL",
    "lon": "REAL",
    "need_help": "INTEGER DEFAULT 0",
    "verified": "INTEGER DEFAULT 0",
    "reporter": "TEXT",
    "assigned_team": "TEXT",
    "created_ts": "INTEGER",
    "expires_ts": "INTEGER",
}

REPORT_POINTS = 10
CONFIRM_POINTS = 2
CONFIRMS_NEEDED = 2


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    a, b = math.radians(lat1), math.radians(lat2)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


class LocalStore:
    def __init__(self, db_path: Path = SQLITE_DB_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
            CREATE TABLE IF NOT EXISTS seen_urls (
                url TEXT PRIMARY KEY,
                platform TEXT,
                discovered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            conn.execute("""
            CREATE TABLE IF NOT EXISTS distress_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_url TEXT UNIQUE,
                platform TEXT,
                is_distress INTEGER,
                urgency_level TEXT,
                water_level TEXT,
                water_level_code TEXT,
                province TEXT,
                district TEXT,
                subdistrict TEXT,
                village_or_community TEXT,
                landmark_detail TEXT,
                needs_json TEXT,
                headcount TEXT,
                contact_info TEXT,
                summary TEXT,
                case_status TEXT DEFAULT 'OPEN',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            have = {r["name"] for r in conn.execute("PRAGMA table_info(distress_cases)")}
            for name, spec in NEW_COLUMNS.items():
                if name not in have:
                    conn.execute(f"ALTER TABLE distress_cases ADD COLUMN {name} {spec}")
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS votes (
                case_id INTEGER NOT NULL,
                device TEXT NOT NULL,
                vote TEXT NOT NULL,
                PRIMARY KEY (case_id, device)
            );
            CREATE TABLE IF NOT EXISTS points (
                device TEXT NOT NULL,
                reason TEXT NOT NULL,
                points INTEGER NOT NULL,
                created_ts INTEGER NOT NULL,
                PRIMARY KEY (device, reason)
            );
            CREATE TABLE IF NOT EXISTS coupons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                provider TEXT NOT NULL,
                how_to_use TEXT NOT NULL,
                cost INTEGER NOT NULL,
                expires_on TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS coupon_codes (
                coupon_id INTEGER NOT NULL,
                code TEXT NOT NULL,
                device TEXT,
                PRIMARY KEY (coupon_id, code)
            );
            CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS alert_subs (
                device TEXT PRIMARY KEY,
                push TEXT,
                email TEXT,
                email_ok INTEGER NOT NULL DEFAULT 0,
                token TEXT UNIQUE NOT NULL,
                places TEXT NOT NULL DEFAULT '[]',
                radius INTEGER NOT NULL DEFAULT 10
            );
            CREATE TABLE IF NOT EXISTS alert_sent (
                device TEXT NOT NULL,
                key TEXT NOT NULL,
                at INTEGER NOT NULL,
                PRIMARY KEY (device, key)
            );
            CREATE INDEX IF NOT EXISTS idx_cases_live ON distress_cases(case_status, expires_ts);
            """)
            conn.commit()

    def is_url_seen(self, url: str) -> bool:
        with self._get_connection() as conn:
            cur = conn.execute("SELECT 1 FROM seen_urls WHERE url = ?", (url,))
            return cur.fetchone() is not None

    def mark_url_seen(self, url: str, platform: str = ""):
        with self._get_connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO seen_urls (url, platform) VALUES (?, ?)",
                (url, platform)
            )
            conn.commit()

    def save_case(self, case_data: Dict[str, Any]) -> bool:
        needs_str = json.dumps(case_data.get("needs", []), ensure_ascii=False)
        loc = case_data.get("location", {})
        hazard = case_data.get("hazard_type") or "flood"
        now = int(time.time())
        with self._get_connection() as conn:
            try:
                # อัปเดตเฉพาะเนื้อหา ไม่แตะ case_status เพื่อไม่ให้เคสที่ทีมกู้ภัยปิดแล้วกลับมาเปิดใหม่
                conn.execute("""
                INSERT INTO distress_cases (
                    source_url, platform, is_distress, urgency_level,
                    water_level, water_level_code, province, district, subdistrict,
                    village_or_community, landmark_detail, needs_json,
                    headcount, contact_info, summary, case_status,
                    hazard_type, lat, lon, need_help, reporter, created_ts, expires_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_url) DO UPDATE SET
                    urgency_level=excluded.urgency_level, water_level=excluded.water_level,
                    water_level_code=excluded.water_level_code, province=excluded.province,
                    district=excluded.district, subdistrict=excluded.subdistrict,
                    village_or_community=excluded.village_or_community,
                    landmark_detail=excluded.landmark_detail, needs_json=excluded.needs_json,
                    headcount=excluded.headcount, contact_info=excluded.contact_info,
                    summary=excluded.summary, hazard_type=excluded.hazard_type
                """, (
                    case_data.get("source_url"),
                    case_data.get("platform", "Unknown"),
                    1 if case_data.get("is_distress") else 0,
                    case_data.get("urgency_level", "MEDIUM"),
                    case_data.get("water_level", "ไม่ระบุ"),
                    case_data.get("water_level_code", "LEVEL_UNKNOWN"),
                    loc.get("province"),
                    loc.get("district"),
                    loc.get("subdistrict"),
                    loc.get("village_or_community"),
                    loc.get("landmark_detail"),
                    needs_str,
                    case_data.get("headcount") or "ไม่ระบุ",
                    case_data.get("contact_info") or "ไม่ระบุ",
                    case_data.get("summary", ""),
                    case_data.get("case_status", "OPEN"),
                    hazard,
                    case_data.get("lat"),
                    case_data.get("lon"),
                    1 if case_data.get("need_help") else 0,
                    case_data.get("reporter"),
                    now,
                    now + HAZARDS[hazard]["hours"] * 3600,
                ))
                conn.commit()
                return True
            except Exception as e:
                print(f"Error saving to local sqlite: {e}")
                return False

    def get_all_cases(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cur = conn.execute("SELECT * FROM distress_cases ORDER BY id DESC")
            rows = cur.fetchall()
            results = []
            for r in rows:
                item = dict(r)
                item["needs"] = json.loads(item.get("needs_json") or "[]")
                results.append(item)
            return results

    # ---------- เว็บแอพ ----------

    def _rows(self, sql: str, args: tuple = ()) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, args)]
        for r in rows:
            if "needs_json" in r:
                r["needs"] = json.loads(r.pop("needs_json") or "[]")
        return rows

    _WITH_VOTES = """
        SELECT c.*,
            (SELECT COUNT(*) FROM votes v WHERE v.case_id = c.id AND v.vote = 'still') AS still,
            (SELECT COUNT(*) FROM votes v WHERE v.case_id = c.id AND v.vote = 'gone') AS gone
        FROM distress_cases c
    """

    def get_case(self, case_id: int) -> Optional[Dict[str, Any]]:
        rows = self._rows(self._WITH_VOTES + " WHERE c.id = ?", (case_id,))
        return rows[0] if rows else None

    def get_case_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        rows = self._rows(self._WITH_VOTES + " WHERE c.source_url = ?", (url,))
        return rows[0] if rows else None

    def live_cases(self) -> List[Dict[str, Any]]:
        """รายงานที่ยังไม่ปิด ยังไม่หมดเวลา และมีพิกัด (คำขอความช่วยเหลือไม่หมดเวลาเอง ต้องมีทีมปิดให้)"""
        return self._rows(
            self._WITH_VOTES + """ WHERE c.lat IS NOT NULL AND c.case_status IN ('OPEN', 'IN_PROGRESS')
            AND (c.need_help = 1 OR c.expires_ts > ?) ORDER BY c.id DESC LIMIT 2000""",
            (int(time.time()),),
        )

    def staff_cases(self, include_closed: bool = False) -> List[Dict[str, Any]]:
        where = "" if include_closed else " WHERE c.case_status IN ('OPEN', 'IN_PROGRESS')"
        return self._rows(self._WITH_VOTES + where + """
            ORDER BY c.need_help DESC,
                CASE c.urgency_level WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
                c.id DESC LIMIT 500""")

    def find_duplicate(self, hazard: str, lat: float, lon: float, reporter: str) -> Optional[Dict[str, Any]]:
        """เหตุชนิดเดียวกันในระยะ 300 เมตร ภายใน 3 ชม. ที่คนอื่นแจ้งไว้แล้ว"""
        since = int(time.time()) - 3 * 3600
        for c in self.live_cases():
            if (c["hazard_type"] == hazard and not c["need_help"] and c["reporter"] != reporter
                    and (c["created_ts"] or 0) >= since and distance_km(lat, lon, c["lat"], c["lon"]) <= 0.3):
                return c
        return None

    def vote(self, case_id: int, device: str, vote: str) -> Optional[Dict[str, Any]]:
        case = self.get_case(case_id)
        if not case or case["case_status"] not in ("OPEN", "IN_PROGRESS"):
            return None
        if case["reporter"] == device and vote == "still":
            return case  # ยืนยันรายงานของตัวเองไม่นับ
        now = int(time.time())
        with self._get_connection() as conn:
            conn.execute("INSERT INTO votes VALUES (?, ?, ?) ON CONFLICT(case_id, device) DO UPDATE SET vote = excluded.vote",
                         (case_id, device, vote))
            if vote == "still":
                conn.execute("UPDATE distress_cases SET expires_ts = ? WHERE id = ?",
                             (now + HAZARDS[case["hazard_type"]]["hours"] * 3600, case_id))
        case = self.get_case(case_id)
        # คนทั่วไปปิดคำขอความช่วยเหลือไม่ได้ ต้องให้ทีมกู้ภัยปิดเท่านั้น
        owner_closed = case["reporter"] == device and vote == "gone"
        crowd_closed = case["gone"] >= CONFIRMS_NEEDED and case["gone"] > case["still"]
        if (owner_closed or crowd_closed) and not case["need_help"]:
            with self._get_connection() as conn:
                conn.execute("UPDATE distress_cases SET case_status = 'RESOLVED' WHERE id = ?", (case_id,))
            case["case_status"] = "RESOLVED"
        return case

    def set_status(self, case_id: int, status: str, team: str = "") -> Optional[Dict[str, Any]]:
        """ทีมกู้ภัยเปลี่ยนสถานะ: รับเคส ปิดเคส ยืนยันว่าจริง หรือทิ้งรายงานเท็จ"""
        case = self.get_case(case_id)
        if not case:
            return None
        now = int(time.time())
        with self._get_connection() as conn:
            if status == "IN_PROGRESS":
                # เงื่อนไขใน WHERE กันสองทีมกดรับเคสเดียวกันพร้อมกัน
                cur = conn.execute("""UPDATE distress_cases SET case_status = 'IN_PROGRESS', assigned_team = ?, verified = 1
                    WHERE id = ? AND case_status = 'OPEN'""", (team, case_id))
                if cur.rowcount == 0:
                    raise ValueError(f"เคสนี้มีทีมรับแล้ว: {case['assigned_team'] or 'ไม่ระบุทีม'}")
            elif status == "VERIFIED":
                conn.execute("UPDATE distress_cases SET verified = 1 WHERE id = ?", (case_id,))
            else:
                conn.execute("UPDATE distress_cases SET case_status = ? WHERE id = ?", (status, case_id))
            if status in ("IN_PROGRESS", "VERIFIED"):
                # แต้มให้เฉพาะเหตุที่เจ้าหน้าที่ยืนยันว่าจริง และ PRIMARY KEY กันได้แต้มซ้ำจากเคสเดิม
                give = [(case["reporter"], REPORT_POINTS)] if case["reporter"] else []
                give += [(r["device"], CONFIRM_POINTS) for r in conn.execute(
                    "SELECT device FROM votes WHERE case_id = ? AND vote = 'still'", (case_id,))]
                conn.executemany("INSERT OR IGNORE INTO points VALUES (?, ?, ?, ?)",
                                 [(d, f"case:{case_id}", n, now) for d, n in give])
        return self.get_case(case_id)

    def balance(self, device: str) -> int:
        return self._rows("SELECT COALESCE(SUM(points), 0) AS n FROM points WHERE device = ?", (device,))[0]["n"]

    def my_reports(self, device: str) -> List[Dict[str, Any]]:
        return self._rows(self._WITH_VOTES + " WHERE c.reporter = ? ORDER BY c.id DESC LIMIT 30", (device,))

    def add_coupon(self, title: str, provider: str, how_to_use: str, cost: int, expires_on: str, codes: List[str]) -> int:
        with self._get_connection() as conn:
            cid = conn.execute("INSERT INTO coupons (title, provider, how_to_use, cost, expires_on) VALUES (?, ?, ?, ?, ?)",
                               (title, provider, how_to_use, cost, expires_on)).lastrowid
            conn.executemany("INSERT OR IGNORE INTO coupon_codes (coupon_id, code) VALUES (?, ?)", [(cid, c) for c in codes])
            return cid

    def coupons(self) -> List[Dict[str, Any]]:
        return self._rows("""SELECT c.*, (SELECT COUNT(*) FROM coupon_codes k WHERE k.coupon_id = c.id AND k.device IS NULL) AS remaining
            FROM coupons c WHERE c.expires_on >= date('now', '+7 hours') ORDER BY c.cost""")

    def my_coupons(self, device: str) -> List[Dict[str, Any]]:
        return self._rows("""SELECT c.id, c.title, c.provider, c.how_to_use, c.expires_on, k.code FROM coupon_codes k
            JOIN coupons c ON c.id = k.coupon_id WHERE k.device = ? ORDER BY c.expires_on""", (device,))

    def redeem(self, coupon_id: int, device: str) -> str:
        """แลกคูปอง: ตรวจแต้ม ตัดแต้ม และจองโค้ดใน transaction เดียว กันโค้ดหลุดซ้ำสองคน"""
        conn = self._get_connection()
        conn.isolation_level = None
        try:
            conn.execute("BEGIN IMMEDIATE")
            c = conn.execute("SELECT * FROM coupons WHERE id = ? AND expires_on >= date('now', '+7 hours')", (coupon_id,)).fetchone()
            if not c:
                raise ValueError("ไม่พบคูปองนี้ หรือหมดอายุแล้ว")
            if conn.execute("SELECT 1 FROM coupon_codes WHERE coupon_id = ? AND device = ?", (coupon_id, device)).fetchone():
                raise ValueError("คุณแลกคูปองนี้ไปแล้ว ดูโค้ดได้ในคูปองของฉัน")
            have = conn.execute("SELECT COALESCE(SUM(points), 0) FROM points WHERE device = ?", (device,)).fetchone()[0]
            if have < c["cost"]:
                raise ValueError(f"แต้มไม่พอ ต้องใช้ {c['cost']} แต้ม ตอนนี้มี {have} แต้ม")
            row = conn.execute("SELECT code FROM coupon_codes WHERE coupon_id = ? AND device IS NULL LIMIT 1", (coupon_id,)).fetchone()
            if not row:
                raise ValueError("คูปองนี้หมดแล้ว")
            conn.execute("UPDATE coupon_codes SET device = ? WHERE coupon_id = ? AND code = ?", (device, coupon_id, row["code"]))
            conn.execute("INSERT INTO points VALUES (?, ?, ?, ?)", (device, f"coupon:{coupon_id}", -c["cost"], int(time.time())))
            conn.execute("COMMIT")
            return row["code"]
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    # ---------- แจ้งเตือนเหตุใกล้บ้าน ----------

    def setting(self, name: str, default: str) -> str:
        """อ่านค่า ถ้ายังไม่มีให้เก็บค่า default ไว้แล้วใช้ค่านั้นตลอดไป"""
        with self._get_connection() as conn:
            conn.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (name, default))
            return conn.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()[0]

    def save_alerts(self, device: str, **values: Any) -> Dict[str, Any]:
        """แก้เฉพาะค่าที่ส่งมา: push, places (เก็บเป็น JSON), email, email_ok, radius"""
        with self._get_connection() as conn:
            conn.execute("INSERT OR IGNORE INTO alert_subs (device, token) VALUES (?, ?)", (device, secrets.token_urlsafe(24)))
            for name in ("push", "places", "email", "email_ok", "radius"):
                if name in values:
                    v = values[name]
                    v = json.dumps(v, ensure_ascii=False) if name in ("push", "places") and v is not None else v
                    conn.execute(f"UPDATE alert_subs SET {name} = ? WHERE device = ?", (v, device))
        return self.get_alerts(device)

    def get_alerts(self, device: str) -> Optional[Dict[str, Any]]:
        return next(iter(self._alert_rows("WHERE device = ?", (device,))), None)

    def alert_subs(self) -> List[Dict[str, Any]]:
        return self._alert_rows("WHERE push IS NOT NULL OR email_ok = 1", ())

    def _alert_rows(self, where: str, args: tuple) -> List[Dict[str, Any]]:
        rows = self._rows("SELECT * FROM alert_subs " + where, args)
        return [{**r, "push": json.loads(r["push"]) if r["push"] else None, "places": json.loads(r["places"])} for r in rows]

    def drop_alerts(self, device: str) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM alert_subs WHERE device = ?", (device,))
            conn.execute("DELETE FROM alert_sent WHERE device = ?", (device,))

    def email_link(self, token: str, ok: bool) -> bool:
        """ลิงก์ในอีเมล: ยืนยันรับ หรือเลิกรับ (เลิกรับจะลบอีเมลทิ้ง)"""
        sql = "UPDATE alert_subs SET email_ok = 1 WHERE token = ? AND email IS NOT NULL" if ok else \
            "UPDATE alert_subs SET email_ok = 0, email = NULL WHERE token = ?"
        with self._get_connection() as conn:
            return conn.execute(sql, (token,)).rowcount > 0

    def unsent(self, device: str, found: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """ตัดเรื่องที่เตือนไปแล้วใน 24 ชม. ถ้าระดับแรงขึ้น key จะเปลี่ยนและเตือนใหม่"""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM alert_sent WHERE at < ?", (int(time.time()) - 86400,))
            sent = {r[0] for r in conn.execute("SELECT key FROM alert_sent WHERE device = ?", (device,))}
        return [f for f in found if f["key"] not in sent]

    def mark_sent(self, device: str, keys: List[str]) -> None:
        with self._get_connection() as conn:
            conn.executemany("INSERT OR REPLACE INTO alert_sent VALUES (?, ?, ?)", [(device, k, int(time.time())) for k in keys])
