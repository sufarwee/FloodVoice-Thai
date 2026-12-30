# Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
import os
import sqlite3
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ["SQLITE_DB_PATH"] = str(Path(tempfile.mkdtemp()) / "web.db")
os.environ["STAFF_KEY"] = "test-staff"

import http_ece
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi.testclient import TestClient

from database.local_store import LocalStore
from src.ai.analyzer import MultimodalAnalyzer
from src.web import app as web
from src.web import notify
from src.web.feeds import parse_rain, parse_road, parse_water

STAFF = {"X-Staff-Key": "test-staff"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "store", LocalStore(tmp_path / "t.db"))
    monkeypatch.setattr(web, "staff_key", "test-staff")
    monkeypatch.setattr(web, "send_alerts", lambda case: [])
    web._hits.clear()
    return TestClient(web.app)  # ไม่เข้า lifespan จึงไม่ยิงออกเน็ต


def who(name):
    return {"X-Device": name * 24}


def report(client, name="a", **extra):
    body = {"hazard": "crash", "level": "HIGH", "lat": 13.75, "lon": 100.5, "client_id": str(uuid.uuid4()), **extra}
    return client.post("/api/reports", json=body, headers=who(name))


def test_help_request_hides_private_data_from_public(client):
    r = report(client, hazard="flood", need_help=True, contact="0812345678", headcount="ยาย 1 คน", detail="บ้านเลขที่ 9", place="ซอยวัด",
               lat=13.75678, lon=100.51234)
    assert r.status_code == 200
    seen = client.get("/api/events").text
    for secret in ("0812345678", "ยาย", "บ้านเลขที่", "ซอยวัด", "13.75678", "100.51234"):
        assert secret not in seen
    full = client.get("/api/staff/cases", headers=STAFF).json()["cases"][0]
    assert full["contact_info"] == "0812345678" and full["lat"] == 13.75678
    assert "reporter" not in full


def test_crowd_cannot_close_help_request(client):
    cid = report(client, need_help=True).json()["case"]["case_id"]
    for n in "bcd":
        client.post(f"/api/reports/{cid}/vote", json={"vote": "gone"}, headers=who(n))
    assert len(client.get("/api/events").json()["events"]) == 1


def test_two_gone_votes_close_normal_report(client):
    cid = report(client).json()["case"]["case_id"]
    client.post(f"/api/reports/{cid}/vote", json={"vote": "gone"}, headers=who("b"))
    assert len(client.get("/api/events").json()["events"]) == 1
    client.post(f"/api/reports/{cid}/vote", json={"vote": "gone"}, headers=who("c"))
    assert client.get("/api/events").json()["events"] == []


def test_same_incident_merges_and_retry_does_not_duplicate(client):
    first = report(client).json()["case"]["case_id"]
    again = report(client, "b", lat=13.7505).json()
    assert again["merged"] and again["case"]["case_id"] == first and again["case"]["still"] == 1
    cid = str(uuid.uuid4())
    a = report(client, "c", hazard="fire", client_id=cid).json()
    b = report(client, "c", hazard="fire", client_id=cid).json()
    assert a["case"]["case_id"] == b["case"]["case_id"]


def test_points_need_staff_and_coupon_code_is_used_once(client):
    cid = report(client).json()["case"]["case_id"]
    client.post(f"/api/reports/{cid}/vote", json={"vote": "still"}, headers=who("b"))
    assert client.get("/api/me", headers=who("a")).json()["points"] == 0
    for _ in range(2):  # กดยืนยันซ้ำต้องไม่ได้แต้มซ้ำ
        client.post(f"/api/staff/cases/{cid}/status", json={"status": "VERIFIED"}, headers=STAFF)
    assert client.get("/api/me", headers=who("a")).json()["points"] == 10
    assert client.get("/api/me", headers=who("b")).json()["points"] == 2
    coupon = client.post("/api/staff/coupons", headers=STAFF, json={
        "title": "กาแฟ", "provider": "ร้านตัวอย่าง", "how_to_use": "โชว์โค้ด", "cost": 10, "expires_on": "2099-01-01", "codes": ["AAA"]}).json()["id"]
    assert client.post(f"/api/coupons/{coupon}/redeem", headers=who("b")).status_code == 409
    assert client.post(f"/api/coupons/{coupon}/redeem", headers=who("a")).json()["code"] == "AAA"
    assert client.post(f"/api/coupons/{coupon}/redeem", headers=who("a")).status_code == 409
    me = client.get("/api/me", headers=who("a")).json()
    assert me["points"] == 0 and me["mine"][0]["code"] == "AAA"


def test_staff_routes_need_key_and_one_team_per_case(client):
    cid = report(client).json()["case"]["case_id"]
    assert client.get("/api/staff/cases", headers={"X-Staff-Key": "wrong"}).status_code == 401
    take = lambda team: client.post(f"/api/staff/cases/{cid}/status", json={"status": "IN_PROGRESS", "team": team}, headers=STAFF)
    assert take("ทีม 1").status_code == 200
    assert take("ทีม 2").status_code == 409


def test_bad_input_and_flooding_are_refused(client):
    assert report(client, lat=51.5).status_code == 422
    assert report(client, hazard="quake").status_code == 422
    codes = [report(client, "z", hazard="other").status_code for _ in range(8)]
    assert codes[0] == 200 and codes[-1] == 429


def test_old_database_upgrades_and_closed_case_stays_closed(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:
        c.execute("""CREATE TABLE distress_cases (id INTEGER PRIMARY KEY AUTOINCREMENT, source_url TEXT UNIQUE, platform TEXT, is_distress INTEGER,
            urgency_level TEXT, water_level TEXT, water_level_code TEXT, province TEXT, district TEXT, subdistrict TEXT, village_or_community TEXT,
            landmark_detail TEXT, needs_json TEXT, headcount TEXT, contact_info TEXT, summary TEXT, case_status TEXT DEFAULT 'OPEN',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("INSERT INTO distress_cases (source_url, summary) VALUES ('https://x/1', 'เคสเก่า')")
    store = LocalStore(path)
    assert store.get_all_cases()[0]["hazard_type"] == "flood"
    store.set_status(1, "RESOLVED")
    store.save_case({"source_url": "https://x/1", "summary": "ใหม่"})
    case = store.get_case(1)
    assert case["case_status"] == "RESOLVED" and case["summary"] == "ใหม่"


@pytest.mark.parametrize("text,hazard,level", [
    ("รถชนกันสองคัน มีคนเจ็บ แยกบางนา", "crash", "HIGH"),
    ("ไฟไหม้บ้าน มีคนติดอยู่ชั้นสอง", "fire", "CRITICAL"),
    ("คลื่นซัดฝั่งแรงมาก หัวหิน", "wave", "MEDIUM"),
    ("น้ำท่วมถึงเอว อยุธยา", "flood", "HIGH"),
    ("ต้นไม้ล้มขวางถนน", "storm", "MEDIUM"),
])
def test_text_is_understood_without_ai(text, hazard, level):
    r = MultimodalAnalyzer()._heuristic_fallback(text)
    assert (r.hazard_type.value, r.urgency_level.value) == (hazard, level)
    assert "น้ำดื่ม" not in r.needs  # เคยเพิ่มให้ทุกเคสเพราะคำว่า น้ำท่วม


def test_flood_level_on_web_is_water_depth(client):
    r = client.post("/api/parse", json={"text": "น้ำท่วมถึงเอว มีคนแก่ติดเตียง ขอเรือ"}, headers=who("a")).json()
    assert (r["hazard"], r["level"], r["need_help"]) == ("flood", "HIGH", True)


def sensor(**extra):
    return {"id": "water-1", "hazard": "flood", "level": "HIGH", "title": "น้ำล้นตลิ่ง", "detail": "", "lat": 19.9, "lon": 99.8, "kind": "sensor", "source": "ทดสอบ", **extra}


PUSH = {"endpoint": "https://fcm.googleapis.com/fcm/send/x", "keys": {"p256dh": "a", "auth": "b"}}
MOM = [{"name": "บ้านแม่", "lat": 19.91, "lon": 99.83}, {"name": "บ้านฉัน", "lat": 13.75, "lon": 100.5}]


def test_far_home_alert_is_sent_once_and_retries_after_failure(client, monkeypatch):
    assert client.post("/api/alerts", json={"places": MOM, "radius": 10, "push": PUSH}, headers=who("a")).json()["push"]
    sent, works = [], [False]
    monkeypatch.setattr(notify, "send_push", lambda store, device, push, title, body: sent.append(title) or works[0])
    notify.run(web.store, [sensor()])
    works[0] = True
    for _ in range(3):
        notify.run(web.store, [sensor()])
    assert sent == ["บ้านแม่: น้ำล้นตลิ่ง"] * 2  # ครั้งแรกส่งไม่ผ่าน ครั้งที่สองผ่าน แล้วไม่ซ้ำอีก
    notify.run(web.store, [sensor(level="CRITICAL")])
    assert len(sent) == 3
    client.post("/api/alerts/off", json={}, headers=who("a"))
    notify.run(web.store, [sensor(id="water-2")])
    assert len(sent) == 3 and web.store.alert_subs() == []


def test_unconfirmed_or_private_or_minor_events_do_not_wake_people():
    person = dict(kind="report", verified=False, still=0, need_help=False)
    assert notify.worth_waking(sensor())
    assert not notify.worth_waking(sensor(level="MEDIUM"))
    assert not notify.worth_waking(sensor(hazard="crash"))
    assert not notify.worth_waking(sensor(**person))
    assert notify.worth_waking(sensor(**{**person, "verified": True}))
    assert not notify.worth_waking(sensor(**{**person, "verified": True, "need_help": True}))


@pytest.mark.parametrize("url", ["http://fcm.googleapis.com/x", "https://127.0.0.1/x", "https://evil.com/fcm.googleapis.com", "https://fcm.googleapis.com.evil.com/", "https://fcm.googleapis.com:8080/x"])
def test_push_only_goes_to_real_push_services(client, url):
    assert client.post("/api/alerts", json={"places": MOM, "radius": 10, "push": {**PUSH, "endpoint": url}}, headers=who("a")).status_code == 422


def test_push_message_is_signed_and_readable_by_the_browser(tmp_path):
    """ส่งผ่านไลบรารีจริงไปเซิร์ฟเวอร์ปลอมในเครื่อง แล้วถอดรหัสแบบที่เบราว์เซอร์ทำ"""
    got, code = [], [201]

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.headers["Authorization"], self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(code[0])
            self.end_headers()

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    key, auth = ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
    push = {"endpoint": f"http://127.0.0.1:{server.server_port}/x", "keys": {
        "p256dh": notify._b64(key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)), "auth": notify._b64(auth)}}
    store = LocalStore(tmp_path / "p.db")
    store.save_alerts("d", push=push)
    assert notify.send_push(store, "d", push, "บ้านแม่", "น้ำล้นตลิ่ง")
    assert got[0][0].startswith("vapid ") and "น้ำล้นตลิ่ง" in http_ece.decrypt(got[0][1], private_key=key, auth_secret=auth).decode()
    code[0] = 410  # ผู้ใช้ปิดแจ้งเตือนที่เบราว์เซอร์แล้ว ต้องเลิกส่ง
    assert not notify.send_push(store, "d", push, "x", "y") and store.get_alerts("d")["push"] is None
    server.shutdown()


def test_email_needs_setup_then_owner_confirmation(client, monkeypatch):
    body = {"places": MOM, "radius": 10, "email": "me@example.com"}
    assert client.post("/api/alerts", json=body, headers=who("a")).status_code == 409
    monkeypatch.setattr(notify, "EMAIL_ON", True)
    mails = []
    monkeypatch.setattr(notify, "send_email", lambda to, subject, text: mails.append(text) or True)
    assert not client.post("/api/alerts", json=body, headers=who("a")).json()["email_ok"]
    notify.run(web.store, [sensor()])
    assert len(mails) == 1  # มีแค่จดหมายยืนยัน ยังไม่ส่งเตือน
    token = mails[0].split("t=")[1].split()[0]
    client.get(f"/alerts/confirm?t={token}")
    assert not client.get("/api/alerts", headers=who("a")).json()["email_ok"]  # แค่เปิดลิงก์ยังไม่นับ
    client.post(f"/alerts/confirm?t={token}")
    notify.run(web.store, [sensor()])
    assert len(mails) == 2 and "บ้านแม่" in mails[1]
    client.post(f"/alerts/stop?t={token}")
    assert client.get("/api/alerts", headers=who("a")).json()["email"] == ""


def test_feeds_drop_broken_stations_and_expired_events():
    now = 1798610000  # 2026-12-30 12:53 เวลาไทย
    geo = {"province_name": {"th": "แพร่"}}
    def st(i, pct, gap, text, at="2026-12-30 12:00"):
        return {"station": {"id": i, "tele_station_lat": 18, "tele_station_long": 100, "tele_station_name": {"th": "ก"}},
                "storage_percent": pct, "waterlevel_msl": "1.5", "diff_wl_bank": gap, "diff_wl_bank_text": text, "waterlevel_datetime": at, "geocode": geo}
    data = {"waterlevel_data": {"data": [
        st(1, "714", "24.01", "ล้นตลิ่ง (ม.)"), st(2, "107", "0.20", "ล้นตลิ่ง (ม.)"), st(3, "95", "0.4", "ต่ำกว่าตลิ่ง (ม.)"),
        st(4, "107", "0.20", "ล้นตลิ่ง (ม.)", "2026-12-28 00:00"), st(5, None, "", "")]}}
    assert [(e["id"], e["level"]) for e in parse_water(data, now)] == [("water-2", "HIGH"), ("water-3", "MEDIUM")]
    road = {"eid": "1", "icon": "accident", "title": "ก", "description": "", "latitude": "13.7", "longitude": "100.5", "start": "2026-12-30 12:00:00"}
    assert len(parse_road([{**road, "stop": "2026-12-30 13:30:00"}, {**road, "stop": "2026-12-30 12:30:00"}, {**road, "icon": "event", "stop": "2027-01-01 00:00:00"}], now)) == 1
    rain = {"rain_24h": 95, "rainfall_datetime": "2026-12-30 12:00", "station": {"id": 9, "tele_station_lat": 18, "tele_station_long": 100}, "geocode": geo}
    assert parse_rain({"data": [rain, {**rain, "rain_24h": 10}]}, now)[0]["level"] == "HIGH"


def test_river_trend_needs_an_hour_and_ignores_jumps():
    from src.web.feeds import rise_cm
    assert rise_cm([(0, 1.0), (3600, 1.2)]) == 20 and rise_cm([(0, 9.0), (7200, 1.0), (14400, 1.1)]) == 10
    assert rise_cm([(0, 1.0), (600, 1.5)]) is None and rise_cm([(0, 1.0), (3600, 9.0)]) is None


def test_old_dam_readings_are_dropped():
    from src.web.feeds import parse_dams
    now = 1798610000
    dam = {"dam_date": "2026-12-30", "dam_storage_percent": 51.7, "dam": {"id": 1, "dam_name": {"th": "ลำปาว"}, "dam_lat": 16.6, "dam_long": 103.4}}
    got = parse_dams({"data": {"dam_daily": [dam, {**dam, "dam_date": "2026-12-29", "dam_storage_percent": 81}, {**dam, "dam_date": "2020-11-09"}, {**dam, "dam_storage_percent": None}, {**dam, "dam_storage_percent": 0}]}}, now)
    assert [d["pct"] for d in got] == [52]


def test_rain_outlook_uses_the_heaviest_three_days_of_each_window():
    from src.web.outlook import rain_ahead
    days = {"time": [f"2026-09-0{i}" for i in range(1, 9)], "precipitation_sum": [0, 30, 30, 30, 0, 5, 5, 5]}
    got = rain_ahead(days, {"p95": 60, "p98": 90}, "2026-09-01")
    assert got["soon"] == {"level": "HIGH", "mm": 90} and got["later"] == {"level": "", "mm": 15}
    days["precipitation_sum"][5] = None
    assert rain_ahead(days, {"p95": 60, "p98": 90}, "2026-09-01")["later"] is None


def test_tide_ignores_peaks_that_already_passed():
    from src.web.outlook import tide_ahead
    hours = {"time": ["2026-12-30T01:00", "2026-12-30T05:00"], "sea_level_height_msl": [9, 2.0]}
    assert tide_ahead(hours, {"p95": 1.9, "p98": 2.5}, "2026-12-30T04:00")["level"] == "MEDIUM"


def test_stale_outlook_is_hidden():
    from src.web.outlook import Outlook
    o = Outlook()
    o.rain = {"สงขลา": {"soon": {"level": "HIGH", "mm": 200}, "later": None}}
    assert o.provinces() == []


@pytest.mark.parametrize("text,wanted", [
    ("ข่าว น้ำท่วมเชียงราย ระดับน้ำลดลงแล้ว", False), ("รับทำประกันน้ำท่วม โปรโมชั่น", False),
    ("ช่วยด้วย น้ำท่วมถึงอก ติดอยู่ 4 คน", True), ("รถชน มีคนติดในรถ", True)])
def test_news_and_ads_are_not_distress(text, wanted):
    from src.ai.analyzer import MultimodalAnalyzer
    assert MultimodalAnalyzer().analyze(text).is_distress is wanted


def test_phone_is_kept_for_the_team_but_masked_for_export():
    from main import _masked
    from src.ai.analyzer import MultimodalAnalyzer
    r = MultimodalAnalyzer().analyze("ช่วยด้วย น้ำท่วม โทร 081-234-5678")
    assert r.contact_info == "081-234-5678" and "081" not in r.summary
    assert "081" not in str(_masked(r.model_dump(mode="json")))
