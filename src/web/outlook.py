# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps
# https://github.com/sufarwee — sufarwee@gmail.com
"""คาดการณ์ฝนหนัก 7 วันรายจังหวัด และน้ำทะเลหนุน เทียบกับสถิติของพื้นที่เอง

แสดงในแอพเท่านั้น ไม่เด้งเตือน เพราะสัญญาณราวครึ่งหนึ่งเป็นสัญญาณหลอก (วัดย้อนหลัง พ.ค. 2024 - ธ.ค. 2025 เทียบ ERA5:
ล่วงหน้า 1 วัน จับฝนหนักมากได้ 70% หลอก 48%, ล่วงหน้า 5 วัน 59% และ 58%)
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

import requests

TH = timezone(timedelta(hours=7))
LIMITS = json.loads((Path(__file__).parents[1] / "data" / "outlook_limits.json").read_text(encoding="utf-8"))
RAIN, TIDE = LIMITS["rain"], LIMITS["tide"]
TTL, RETRY = 3 * 3600, 1800  # Open-Meteo ฟรีจำกัด 10,000 หน่วยต่อวัน รอบหนึ่งใช้ราว 100
MAX_AGE = 12 * 3600


def level(value: float, limit: Dict[str, float]) -> str:
    return "HIGH" if value >= limit["p98"] else "MEDIUM" if value >= limit["p95"] else ""


def rain_ahead(daily: Dict[str, List[Any]], limit: Dict[str, float], today: str) -> Dict[str, Any]:
    """ฝนรวม 3 วันสูงสุดของสองช่วง: วันนี้ถึง 3 วันข้างหน้า และ 4-7 วันข้างหน้า"""
    by_day = dict(zip(daily["time"], daily["precipitation_sum"]))
    start = datetime.strptime(today, "%Y-%m-%d")
    days = [by_day.get((start + timedelta(days=i)).strftime("%Y-%m-%d")) for i in range(8)]
    out: Dict[str, Any] = {}
    for key, starts in (("soon", (0, 1)), ("later", (4, 5))):
        sums = [sum(days[s:s + 3]) for s in starts if None not in days[s:s + 3]]
        out[key] = {"level": level(max(sums), limit), "mm": round(max(sums))} if sums else None
    return out


def tide_ahead(hourly: Dict[str, List[Any]], limit: Dict[str, float], now: str) -> Any:
    ahead = [(v, t) for t, v in zip(hourly["time"], hourly["sea_level_height_msl"]) if v is not None and t >= now]
    if not ahead:
        return None
    high, at = max(ahead)
    return {"level": level(high, limit), "at": int(datetime.fromisoformat(at).replace(tzinfo=TH).timestamp())}


def _ask(url: str, points: Dict[str, Dict[str, float]], **params) -> List[Dict[str, Any]]:
    res = requests.get(url, timeout=60, headers={"User-Agent": "FloodVoice/2.0"}, params={
        "latitude": ",".join(str(p["lat"]) for p in points.values()),
        "longitude": ",".join(str(p["lon"]) for p in points.values()), "timezone": "Asia/Bangkok", **params})
    res.raise_for_status()
    data = res.json()
    if len(data) != len(points):
        raise ValueError("จำนวนจุดที่ได้ไม่ครบ")
    return data


class Outlook:
    def __init__(self):
        self.rain: Dict[str, Any] = {}
        self.tide: Dict[str, Any] = {}
        self.ok_at = {"rain": 0, "tide": 0}
        self.next_try = 0.0

    def refresh(self) -> None:
        """เรียกได้ทุกรอบ แต่ดึงจริงทุก 3 ชั่วโมง ส่วนหนึ่งล่มไม่กระทบอีกส่วน"""
        if time.time() < self.next_try:
            return
        now, failed = datetime.now(TH), False
        try:
            # ใช้สูตร ECMWF เพราะวัดย้อนหลังแล้วจับฝนหนักได้มากสุดในสามสูตร
            got = _ask("https://api.open-meteo.com/v1/forecast", RAIN, daily="precipitation_sum", forecast_days=8, models="ecmwf_ifs025")
            self.rain = {n: rain_ahead(x["daily"], RAIN[n], now.strftime("%Y-%m-%d")) for n, x in zip(RAIN, got)}
            self.ok_at["rain"] = int(time.time())
        except Exception as e:
            failed = True
            print(f"[outlook] ฝน: {type(e).__name__}: {e}")
        try:
            got = _ask("https://marine-api.open-meteo.com/v1/marine", TIDE, hourly="sea_level_height_msl", forecast_days=4, cell_selection="sea")
            self.tide = {n: tide_ahead(x["hourly"], TIDE[n], now.strftime("%Y-%m-%dT%H:00")) for n, x in zip(TIDE, got)}
            self.ok_at["tide"] = int(time.time())
        except Exception as e:
            failed = True
            print(f"[outlook] น้ำทะเล: {type(e).__name__}: {e}")
        self.next_try = time.time() + (RETRY if failed else TTL)

    def provinces(self) -> List[Dict[str, Any]]:
        """ข้อมูลเก่าเกิน 12 ชั่วโมงไม่แสดง"""
        fresh = {k: time.time() - t < MAX_AGE for k, t in self.ok_at.items()}
        return [{"name": n, "lat": p["lat"], "lon": p["lon"], **(self.rain.get(n) or {}), "tide": self.tide.get(n) if fresh["tide"] else None}
                for n, p in RAIN.items()] if fresh["rain"] else []
