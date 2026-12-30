# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps
# https://github.com/sufarwee — sufarwee@gmail.com
"""ดึงข้อมูลสดจากแหล่งเปิดที่ไม่ต้องใช้ API key แล้วแปลงเป็นเหตุการณ์รูปแบบเดียวกัน"""
import csv
import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import requests

from src.ai.provinces import PROVINCES

TH = timezone(timedelta(hours=7))
TTL = 600
BOX = (5.5, 20.6, 97.2, 105.8)  # กรอบประเทศไทย ใต้ เหนือ ตะวันตก ตะวันออก
Event = Dict[str, Any]


def _get(url: str) -> requests.Response:
    res = requests.get(url, timeout=30, headers={"User-Agent": "FloodVoice/2.0"})
    res.raise_for_status()
    return res


def _ts(text: str, tz: timezone = TH) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=tz).timestamp())


def _in_box(lat: float, lon: float) -> bool:
    return BOX[0] <= lat <= BOX[1] and BOX[2] <= lon <= BOX[3]


def _event(id: str, hazard: str, level: str, title: str, detail: str, lat: float, lon: float, at: int, source: str, url: str) -> Event:
    return dict(id=id, hazard=hazard, level=level, title=title, detail=detail, lat=round(lat, 5), lon=round(lon, 5),
                at=at, source=source, url=url, kind="sensor")


def _area(geo: Dict[str, Any]) -> str:
    names = [(geo.get(k) or {}).get("th") for k in ("tumbon_name", "amphoe_name", "province_name")]
    return " ".join(n for n in names if n)


def parse_gauges(data: Dict[str, Any], now: int) -> List[Dict[str, Any]]:
    """สถานีวัดน้ำที่เชื่อถือได้ gap คือเมตรที่ต่ำกว่าตลิ่ง ติดลบคือล้น"""
    out = []
    for x in data["waterlevel_data"]["data"]:
        st, pct = x["station"], x.get("storage_percent")
        # ไม่มี storage_percent คือไม่รู้ความสูงตลิ่ง API จะบอกว่าล้นตลิ่งทั้งที่ไม่จริง
        if pct is None or x.get("waterlevel_msl") is None or st.get("tele_station_lat") is None:
            continue
        pct, at = float(pct), _ts(x["waterlevel_datetime"])
        gap = float(x.get("diff_wl_bank") or 0)
        over = "ล้นตลิ่ง" in (x.get("diff_wl_bank_text") or "")
        # สถานีเสียมักส่งค่าหลุดโลก เช่น ล้นตลิ่ง 24 เมตร หรือค้างค่าเก่าหลายวัน จึงตัดทิ้ง
        if now - at > 6 * 3600 or (over and gap > 5) or (pct > 100 and not over):
            continue
        out.append({"id": st["id"], "name": x.get("river_name") or st["tele_station_name"].get("th") or "สถานีวัดน้ำ",
                    "area": _area(x["geocode"]), "lat": round(float(st["tele_station_lat"]), 5), "lon": round(float(st["tele_station_long"]), 5),
                    "gap": -gap if over else gap, "over": over, "near": pct >= 90, "msl": float(x["waterlevel_msl"]), "at": at})
    return out


def parse_water(data: Dict[str, Any], now: int) -> List[Event]:
    return [_event(f"water-{g['id']}", "flood", "HIGH" if g["over"] else "MEDIUM",
                   f"{g['name']} {'ล้นตลิ่ง' if g['over'] else 'ใกล้ล้นตลิ่ง'}",
                   f"{'สูงกว่า' if g['over'] else 'ต่ำกว่า'}ตลิ่ง {abs(g['gap']):.2f} เมตร ที่ {g['area']}",
                   g["lat"], g["lon"], g["at"], "คลังข้อมูลน้ำแห่งชาติ", "https://www.thaiwater.net/water/wl")
            for g in parse_gauges(data, now) if g["over"] or g["near"]]


def rise_cm(history: List[tuple]) -> Any:
    """น้ำขึ้นหรือลงกี่ซม. ในช่วงไม่เกิน 3 ชม. จาก [(เวลา, ระดับ)] ถ้าข้อมูลสั้นกว่า 1 ชม. หรือกระโดดผิดปกติคืน None"""
    (t1, last), recent = history[-1], [h for h in history if history[-1][0] - h[0] <= 3 * 3600]
    cm = round((last - recent[0][1]) * 100)
    return cm if t1 - recent[0][0] >= 3600 and abs(cm) <= 200 else None


def parse_dams(data: Dict[str, Any], now: int) -> List[Dict[str, Any]]:
    out = []
    for x in data["data"]["dam_daily"]:
        d, at = x["dam"], _ts(x["dam_date"])
        # แถวของ กฟผ. ส่งเปอร์เซ็นต์เป็น 0 ทั้งที่มีน้ำ เขื่อนเดียวกันมีค่าจริงในแถวของกรมชลฯ
        if now - at > 3 * 86400 or not x.get("dam_storage_percent") or d.get("dam_lat") is None:
            continue
        out.append({"id": d["id"], "name": d["dam_name"]["th"], "lat": d["dam_lat"], "lon": d["dam_long"], "at": at,
                    "pct": round(float(x["dam_storage_percent"])), "inflow": x.get("dam_inflow"), "released": x.get("dam_released")})
    # สองหน่วยงานรายงานเขื่อนเดียวกันและคิดเปอร์เซ็นต์ต่างกัน ใช้แถวล่าสุดแถวเดียว
    return list({d["name"]: d for d in sorted(out, key=lambda d: d["at"])}.values())


def parse_rain(data: Dict[str, Any], now: int) -> List[Event]:
    out = []
    for x in data["data"]:
        st, mm, at = x["station"], float(x.get("rain_24h") or 0), _ts(x["rainfall_datetime"])
        # เกณฑ์กรมอุตุฯ: ฝนหนัก 35 มม. ขึ้นไป หนักมาก 90 มม. ขึ้นไป
        if mm < 35 or mm > 600 or now - at > 6 * 3600 or st.get("tele_station_lat") is None:
            continue
        out.append(_event(f"rain-{st['id']}", "flood", "HIGH" if mm >= 90 else "MEDIUM",
                          "ฝนตกหนักมาก" if mm >= 90 else "ฝนตกหนัก",
                          f"24 ชม. {mm:.0f} มม. ที่ {_area(x['geocode'])} ระวังน้ำท่วมฉับพลัน",
                          float(st["tele_station_lat"]), float(st["tele_station_long"]), at,
                          "คลังข้อมูลน้ำแห่งชาติ", "https://www.thaiwater.net/weather/rainfall"))
    return out


# ไอคอนของ Longdo ที่เกี่ยวกับความปลอดภัย (ตัดงานเทศกาล รถติด และงานก่อสร้างระยะยาวทิ้ง)
LONGDO = {"accident": ("crash", "HIGH"), "fire": ("fire", "HIGH"), "flood": ("flood", "MEDIUM"),
          "carbreakdown": ("road", "LOW"), "roadclosed": ("road", "HIGH"), "warning": ("road", "MEDIUM")}


def parse_road(data: List[Dict[str, Any]], now: int) -> List[Event]:
    out = []
    for x in data:
        if x["icon"] not in LONGDO or not x.get("stop"):
            continue
        at = _ts(x["start"])
        if _ts(x["stop"]) < now or at > now or now - at > 7 * 86400:
            continue
        hazard, level = LONGDO[x["icon"]]
        out.append(_event(f"road-{x['eid']}", hazard, level, x["title"], x["description"] or "",
                          float(x["latitude"]), float(x["longitude"]), at, "Longdo Traffic / iTIC", "https://traffic.longdo.com"))
    return out


def parse_fire(text: str, now: int) -> List[Event]:
    cells: Dict[tuple, List[Dict[str, str]]] = {}
    for r in csv.DictReader(io.StringIO(text)):
        lat, lon = float(r["latitude"]), float(r["longitude"])
        if r["confidence"] != "low" and _in_box(lat, lon):
            cells.setdefault((round(lat, 1), round(lon, 1)), []).append(r)
    out = []
    for (la, lo), rows in cells.items():
        last = max(rows, key=lambda r: (r["acq_date"], r["acq_time"]))
        at = _ts(f"{last['acq_date']} {last['acq_time'][:2]}:{last['acq_time'][2:]}", timezone.utc)
        n = len(rows)
        out.append(_event(f"fire-{la}-{lo}", "fire", "MEDIUM" if n >= 5 else "LOW", f"จุดความร้อน {n} จุด",
                          "ดาวเทียมเห็นความร้อนผิดปกติ อาจเป็นการเผาในที่โล่งหรือไฟป่า",
                          sum(float(r["latitude"]) for r in rows) / n, sum(float(r["longitude"]) for r in rows) / n,
                          at, "NASA FIRMS", "https://firms.modaps.eosdis.nasa.gov/map/"))
    return out


COAST = [("ภูเก็ต", 7.85, 98.20), ("เขาหลัก พังงา", 8.65, 98.10), ("ระนอง", 9.60, 98.30), ("กระบี่", 7.80, 98.75),
         ("ตรัง", 7.20, 99.20), ("สตูล", 6.60, 99.50), ("เกาะสมุย", 9.50, 100.20), ("ชุมพร", 10.40, 99.50),
         ("นครศรีธรรมราช", 8.50, 100.40), ("สงขลา", 7.30, 100.80), ("ปัตตานี", 7.05, 101.40), ("นราธิวาส", 6.50, 102.00),
         ("หัวหิน", 12.50, 100.20), ("พัทยา", 12.85, 100.75), ("ระยอง", 12.50, 101.40), ("เกาะช้าง ตราด", 11.95, 102.20)]


def parse_wave(data: List[Dict[str, Any]], now: int) -> List[Event]:
    out = []
    for (name, _, _), x in zip(COAST, data):
        hours = [(_ts(t), h) for t, h in zip(x["hourly"]["time"], x["hourly"]["wave_height"]) if h is not None]
        ahead = [(t, h) for t, h in hours if now - 3600 <= t <= now + 24 * 3600]
        if not ahead:
            continue
        t, high = max(ahead, key=lambda p: p[1])
        if high < 2:
            continue
        when = datetime.fromtimestamp(t, TH).strftime("%H:%M")
        out.append(_event(f"wave-{name}", "wave", "HIGH" if high >= 3 else "MEDIUM", f"คลื่นสูง {high:.1f} เมตร ทะเล{name}",
                          f"คาดว่าสูงสุดราว {when} น. " + ("เรือเล็กควรงดออกจากฝั่ง" if high >= 3 else "งดเล่นน้ำ เรือเล็กเดินเรือด้วยความระวัง"),
                          x["latitude"], x["longitude"], now, "Open-Meteo Marine (พยากรณ์)", "https://open-meteo.com/en/docs/marine-weather-api"))
    return out


def parse_air(data: Dict[str, Any], now: int) -> List[Event]:
    out = []
    for x in data["data"]:
        value, at = float(x["pm25"] or 0), _ts(x["dt"][:19])  # dt ลงท้าย Z แต่ค่าจริงเป็นเวลาไทย
        # ค่ามาตรฐานไทยเฉลี่ย 24 ชม. คือ 37.5 มคก./ลบ.ม.
        if value <= 37.5 or now - at > 6 * 3600 or x["pv_tn"] not in PROVINCES:
            continue
        lat, lon = PROVINCES[x["pv_tn"]]
        bad = value > 75
        out.append(_event(f"air-{x['pv_idn']}", "air", "HIGH" if bad else "MEDIUM", f"ฝุ่น PM2.5 {x['pv_tn']} {value:.0f} มคก./ลบ.ม.",
                          "มีผลต่อสุขภาพ งดกิจกรรมกลางแจ้ง" if bad else "เริ่มมีผลต่อสุขภาพ ใส่หน้ากากเมื่อออกนอกบ้าน",
                          lat, lon, at, "GISTDA เช็คฝุ่น (ค่าเฉลี่ยทั้งจังหวัด)", "https://pm25.gistda.or.th"))
    return out


def parse_quake(data: Dict[str, Any], now: int) -> List[Event]:
    out = []
    for f in data["features"]:
        lon, lat, depth = f["geometry"]["coordinates"]
        mag = f["properties"]["mag"] or 0
        if mag < 4 or not (2 <= lat <= 28 and 92 <= lon <= 109):
            continue
        out.append(_event(f"quake-{f['id']}", "quake", "HIGH" if mag >= 6 else "MEDIUM" if mag >= 5 else "LOW",
                          f"แผ่นดินไหวขนาด {mag:.1f}", f"{f['properties']['place']} ลึก {depth:.0f} กม.", lat, lon,
                          f["properties"]["time"] // 1000, "USGS", f["properties"]["url"]))
    return out


SOURCES: Dict[str, tuple] = {
    "น้ำในแม่น้ำ": (lambda: _get("https://api-v3.thaiwater.net/api/v1/thaiwater30/public/waterlevel_load").json(), parse_water),
    "ฝน 24 ชม.": (lambda: _get("https://api-v3.thaiwater.net/api/v1/thaiwater30/public/rain_24h").json(), parse_rain),
    "อุบัติเหตุและถนน": (lambda: _get("https://event.longdo.com/feed/json").json(), parse_road),
    "จุดความร้อน": (lambda: _get("https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_SouthEast_Asia_24h.csv").text, parse_fire),
    "คลื่นทะเล": (lambda: _get("https://marine-api.open-meteo.com/v1/marine?hourly=wave_height&forecast_days=2&timezone=Asia%2FBangkok"
                            f"&latitude={','.join(str(c[1]) for c in COAST)}&longitude={','.join(str(c[2]) for c in COAST)}").json(), parse_wave),
    "ฝุ่น PM2.5": (lambda: _get("https://pm25.gistda.or.th/rest/getPm25byProvince").json(), parse_air),
    "แผ่นดินไหว": (lambda: _get("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson").json(), parse_quake),
}


class Feeds:
    """เก็บผลล่าสุดในหน่วยความจำ ถ้าแหล่งใดล่มจะใช้ผลเดิมและบอกเวลาที่อัปเดตจริง"""

    def __init__(self):
        self.data: Dict[str, Dict[str, Any]] = {n: {"events": [], "ok_at": None, "error": None} for n in SOURCES}
        self.gauges: List[Dict[str, Any]] = []
        self.levels: Dict[int, List[tuple]] = {}  # ระดับน้ำย้อนหลังของแต่ละสถานี ใช้บอกว่าน้ำกำลังขึ้นหรือลง
        self.dams: List[Dict[str, Any]] = []
        self.dams_at = 0

    def _load(self, name: str) -> None:
        fetch, parse = SOURCES[name]
        now = int(time.time())
        try:
            raw = fetch()
            self.data[name] = {"events": parse(raw, now), "ok_at": now, "error": None}
            if parse is parse_water:
                self._keep_gauges(parse_gauges(raw, now))
        except Exception as e:
            print(f"[feeds] {name}: {type(e).__name__}: {e}")
            self.data[name] = {**self.data[name], "error": "ดึงข้อมูลไม่ได้"}

    def _keep_gauges(self, gauges: List[Dict[str, Any]]) -> None:
        for g in gauges:
            past = [h for h in self.levels.get(g["id"], []) if g["at"] - 4 * 3600 <= h[0] < g["at"]]
            self.levels[g["id"]] = past + [(g["at"], g["msl"])]
            g["rise"] = rise_cm(self.levels[g["id"]])
        self.gauges = gauges

    def _load_dams(self) -> None:
        now = int(time.time())
        if now - self.dams_at < 6 * 3600:  # กรมชลฯ อัปเดตวันละครั้ง
            return
        try:
            self.dams, self.dams_at = parse_dams(_get("https://api-v3.thaiwater.net/api/v1/thaiwater30/analyst/dam").json(), now), now
        except Exception as e:
            print(f"[feeds] เขื่อน: {type(e).__name__}: {e}")

    def refresh(self) -> None:
        with ThreadPoolExecutor(len(SOURCES)) as pool:
            list(pool.map(self._load, SOURCES))
        self._load_dams()

    def water(self) -> Dict[str, Any]:
        now = time.time()
        return {"gauges": [g for g in self.gauges if now - g["at"] < 6 * 3600], "dams": [d for d in self.dams if now - d["at"] < 3 * 86400]}

    def start(self, after=lambda: None) -> None:
        def loop():
            while True:
                self.refresh()
                try:
                    after()
                except Exception as e:  # แจ้งเตือนพังต้องไม่ทำให้หยุดดึงข้อมูล
                    print(f"[notify] {type(e).__name__}: {e}")
                time.sleep(TTL)
        threading.Thread(target=loop, daemon=True).start()

    def events(self) -> List[Event]:
        # ข้อมูลที่ดึงไม่สำเร็จนานเกิน 3 ชม. ไม่แสดง เพราะอาจทำให้คนตัดสินใจผิด
        fresh = time.time() - 3 * 3600
        return [e for d in self.data.values() if (d["ok_at"] or 0) > fresh for e in d["events"]]

    def status(self) -> List[Dict[str, Any]]:
        return [{"name": n, "ok_at": d["ok_at"], "error": d["error"], "count": len(d["events"])} for n, d in self.data.items()]
