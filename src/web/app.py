# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps
# https://github.com/sufarwee — sufarwee@gmail.com
"""เว็บแอพ CarePin (FloodVoice): เหตุรอบตัว แจ้งเหตุ หน้ารับเคสของทีมกู้ภัย และแต้มคูปอง"""
import hashlib
import secrets
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from config import STAFF_KEY
from database.local_store import LocalStore
from src.ai.analyzer import MultimodalAnalyzer
from src.ai.provinces import PROVINCES
from src.alerts import send_alerts
from src.hazards import HAZARDS, REPORTABLE
from src.web import notify
from src.web.feeds import BOX, Feeds
from src.web.outlook import Outlook

STATIC = Path(__file__).parent / "static"
store = LocalStore()
feeds = Feeds()
outlook = Outlook()
analyzer = MultimodalAnalyzer()
staff_key = STAFF_KEY or secrets.token_urlsafe(9)


def after_feeds() -> None:
    outlook.refresh()
    notify_homes()


def notify_homes() -> None:
    notify.run(store, [public(c) for c in store.live_cases()] + feeds.events())


@asynccontextmanager
async def lifespan(_: FastAPI):
    feeds.start(after_feeds)
    if not STAFF_KEY:
        print(f"[CarePin] รหัสทีมกู้ภัยชั่วคราว: {staff_key}  (ตั้ง STAFF_KEY ใน .env เพื่อใช้รหัสถาวร)", flush=True)
    yield


app = FastAPI(title="CarePin", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# shortcut: ตัวนับอยู่ในหน่วยความจำของโปรเซสเดียว ถ้ารันหลาย worker ให้ย้ายไป Redis
_hits: Dict[str, deque] = defaultdict(deque)


def limit(key: str, times: int, seconds: int = 600) -> None:
    now = time.time()
    if len(_hits) > 20000:
        for k in [k for k, q in _hits.items() if not q or q[-1] < now - 3600]:
            del _hits[k]
    q = _hits[key]
    while q and q[0] < now - seconds:
        q.popleft()
    if len(q) >= times:
        raise HTTPException(429, "ส่งถี่เกินไป รอสักครู่แล้วลองใหม่ ถ้าเป็นเหตุอันตรายให้โทร 1784 หรือ 1669 ทันที")
    q.append(now)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def device(x_device: str = Header(min_length=20, max_length=80)) -> str:
    # เก็บเฉพาะค่าแฮช คนที่เห็นฐานข้อมูลจะเอาไปสวมสิทธิ์แลกคูปองแทนเจ้าของไม่ได้
    return hashlib.sha256(x_device.encode()).hexdigest()


def staff(request: Request, x_staff_key: str = Header(max_length=200)) -> None:
    if not secrets.compare_digest(x_staff_key.encode(), staff_key.encode()):
        limit(f"login:{client_ip(request)}", 10)
        raise HTTPException(401, "รหัสทีมไม่ถูกต้อง")


class ParseIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)


class ReportIn(BaseModel):
    hazard: str
    level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    lat: float = Field(ge=BOX[0], le=BOX[1])
    lon: float = Field(ge=BOX[2], le=BOX[3])
    detail: str = Field("", max_length=1000)
    place: str = Field("", max_length=200)
    need_help: bool = False
    needs: List[str] = Field(default_factory=list, max_length=12)
    headcount: str = Field("", max_length=100)
    contact: str = Field("", max_length=100)
    client_id: uuid.UUID  # มือถือสร้างเอง ส่งซ้ำตอนเน็ตหลุดจะไม่เกิดเคสซ้ำ


class VoteIn(BaseModel):
    vote: Literal["still", "gone"]


class StatusIn(BaseModel):
    status: Literal["IN_PROGRESS", "RESOLVED", "VERIFIED", "REJECTED"]
    team: str = Field("", max_length=80)


class PlaceIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    lat: float = Field(ge=BOX[0], le=BOX[1])
    lon: float = Field(ge=BOX[2], le=BOX[3])


class PushKeys(BaseModel):
    p256dh: str = Field(max_length=200)
    auth: str = Field(max_length=100)


class PushIn(BaseModel):
    endpoint: str = Field(max_length=1000)
    keys: PushKeys


class AlertsIn(BaseModel):
    places: List[PlaceIn] = Field(max_length=10)
    radius: int = Field(ge=1, le=50)
    push: Optional[PushIn] = None
    email: Optional[str] = Field(None, max_length=200, pattern=r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


class CouponIn(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    provider: str = Field(min_length=2, max_length=80)
    how_to_use: str = Field(min_length=2, max_length=300)
    cost: int = Field(ge=1, le=10000)
    expires_on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    codes: List[str] = Field(min_length=1, max_length=5000)


def public(c: Dict[str, Any]) -> Dict[str, Any]:
    """ข้อมูลที่คนทั่วไปเห็นได้: ไม่มีเบอร์ จำนวนคน หรือรายละเอียดของผู้ขอความช่วยเหลือ"""
    asks = bool(c["need_help"])
    info = HAZARDS[c["hazard_type"]]
    # คำขอความช่วยเหลือมักส่งจากบ้าน จึงปัดพิกัดเหลือราว 1 กม. พิกัดจริงเห็นเฉพาะทีมกู้ภัย
    digits = 2 if asks else 5
    level = info["levels"].get(c["urgency_level"], "")
    return {
        "id": f"case-{c['id']}", "case_id": c["id"], "kind": "report", "hazard": c["hazard_type"], "level": c["urgency_level"],
        "title": "มีคนขอความช่วยเหลือ" if asks else f"{info['label']}: {level}",
        "detail": "รายละเอียดส่งถึงทีมกู้ภัยเท่านั้น ตำแหน่งบนแผนที่เป็นค่าประมาณ" if asks else " ".join(filter(None, [c["landmark_detail"], c["summary"]])),
        "lat": round(c["lat"], digits), "lon": round(c["lon"], digits), "at": c["created_ts"],
        "need_help": asks, "verified": bool(c["verified"]), "status": c["case_status"],
        "still": c["still"], "gone": c["gone"], "source": "ประชาชนแจ้ง", "url": None,
    }


@app.get("/api/config")
def get_config():
    return {
        "hazards": {k: {f: v[f] for f in ("label", "levels", "call")} for k, v in HAZARDS.items()},
        "reportable": REPORTABLE, "provinces": PROVINCES,
        "push_key": notify.vapid(store)[1], "email_on": notify.EMAIL_ON,
    }


@app.get("/api/events")
def get_events():
    return {"now": int(time.time()), "events": [public(c) for c in store.live_cases()] + feeds.events(), "sources": feeds.status(),
            "outlook": outlook.provinces()}


@app.get("/api/water")
def get_water():
    return feeds.water()


@app.post("/api/parse")
def parse_text(body: ParseIn, request: Request, me: str = Depends(device)):
    limit(f"parse:{me}", 20)
    limit(f"parse-ip:{client_ip(request)}", 200)
    r = analyzer.analyze(body.text)
    loc = r.location
    # ในหน้าเว็บ ระดับของน้ำท่วมคือความลึกน้ำ ไม่ใช่ความด่วน (น้ำแค่เอวแต่มีผู้ป่วยติดเตียงต้องไม่ขึ้นว่าน้ำถึงอก)
    depth = {"LEVEL_1_LOW": "LOW", "LEVEL_2_MEDIUM": "MEDIUM", "LEVEL_3_HIGH": "HIGH"}
    level = r.urgency_level.value
    if r.hazard_type.value == "flood":
        level = depth.get(r.water_level_code.value, "CRITICAL" if r.water_level_code.value != "LEVEL_UNKNOWN" else "MEDIUM")
    return {
        "hazard": r.hazard_type.value if r.hazard_type.value in REPORTABLE else "other", "level": level,
        "province": loc.province, "needs": r.needs, "headcount": r.headcount or "", "contact": r.contact_info or "",
        "need_help": bool(r.needs) or any(w in body.text for w in ("ช่วยด้วย", "ขอความช่วยเหลือ", "ติดอยู่")),
    }


@app.post("/api/reports")
def create_report(body: ReportIn, request: Request, tasks: BackgroundTasks, me: str = Depends(device)):
    if body.hazard not in REPORTABLE:
        raise HTTPException(422, "ไม่รู้จักชนิดเหตุนี้")
    url = f"web:{body.client_id}"
    old = store.get_case_by_url(url)
    if old:
        if old["reporter"] != me:
            raise HTTPException(409, "รหัสรายงานซ้ำ กรุณาส่งใหม่")
        return {"case": public(old), "merged": False}
    limit(f"report:{me}", 6)
    limit(f"report-ip:{client_ip(request)}", 100)  # ผู้ใช้มือถือหลายคนใช้ IP เดียวกันได้ จึงตั้งไว้กว้าง
    if not body.need_help:
        same = store.find_duplicate(body.hazard, body.lat, body.lon, me)
        if same:
            return {"case": public(store.vote(same["id"], me, "still")), "merged": True}
    case = {
        "source_url": url, "platform": "Web", "is_distress": True, "hazard_type": body.hazard, "urgency_level": body.level,
        "water_level": HAZARDS["flood"]["levels"][body.level] if body.hazard == "flood" else "ไม่ระบุ",
        "location": {"landmark_detail": body.place.strip()}, "needs": [n[:60] for n in body.needs],
        "headcount": body.headcount.strip(), "contact_info": body.contact.strip(), "summary": body.detail.strip(),
        "lat": body.lat, "lon": body.lon, "need_help": body.need_help, "reporter": me,
    }
    if not store.save_case(case):
        raise HTTPException(500, "บันทึกไม่สำเร็จ ลองส่งอีกครั้ง")
    tasks.add_task(send_alerts, case)
    return {"case": public(store.get_case_by_url(url)), "merged": False}


@app.post("/api/reports/{case_id}/vote")
def vote(case_id: int, body: VoteIn, tasks: BackgroundTasks, me: str = Depends(device)):
    limit(f"vote:{me}", 40)
    case = store.vote(case_id, me, body.vote)
    if not case:
        raise HTTPException(404, "เหตุนี้ปิดไปแล้ว")
    tasks.add_task(notify_homes)
    return {"case": public(case)}


@app.get("/api/me")
def get_me(me: str = Depends(device)):
    return {
        "points": store.balance(me), "coupons": store.coupons(), "mine": store.my_coupons(me),
        "reports": [{**public(c), "title": HAZARDS[c["hazard_type"]]["label"], "detail": c["summary"], "team": c["assigned_team"]}
                    for c in store.my_reports(me) if c["lat"] is not None],
    }


@app.post("/api/coupons/{coupon_id}/redeem")
def redeem(coupon_id: int, me: str = Depends(device)):
    try:
        return {"code": store.redeem(coupon_id, me)}
    except ValueError as e:
        raise HTTPException(409, str(e))


def alerts_state(me: str) -> Dict[str, Any]:
    s = store.get_alerts(me) or {}
    return {"push": bool(s.get("push")), "email": s.get("email") or "", "email_ok": bool(s.get("email_ok"))}


@app.get("/api/alerts")
def get_alerts(me: str = Depends(device)):
    return alerts_state(me)


@app.post("/api/alerts")
def set_alerts(body: AlertsIn, request: Request, me: str = Depends(device)):
    limit(f"alerts:{me}", 40)
    limit(f"alerts-ip:{client_ip(request)}", 300)
    if body.push and not notify.allowed_push(body.push.endpoint):
        raise HTTPException(422, "เบราว์เซอร์นี้ใช้บริการแจ้งเตือนที่ระบบไม่รองรับ")
    if body.email and not notify.EMAIL_ON:
        raise HTTPException(409, "ผู้ดูแลเว็บยังไม่ได้เปิดแจ้งเตือนทางอีเมล")
    values: Dict[str, Any] = {"places": [p.model_dump() for p in body.places], "radius": body.radius}
    if body.push:
        values["push"] = body.push.model_dump()
    old = store.get_alerts(me) or {}
    fresh = body.email and (body.email != old.get("email") or not old.get("email_ok"))
    if fresh:
        limit(f"mail:{me}", 3, 86400)
        limit(f"mail-to:{body.email.lower()}", 3, 86400)  # กันใช้ระบบเราก่อกวนอีเมลคนอื่น
        values.update(email=body.email, email_ok=0)
    sub = store.save_alerts(me, **values)
    if fresh and not notify.send_confirm(body.email, sub["token"]):
        raise HTTPException(502, "ส่งอีเมลยืนยันไม่สำเร็จ ลองใหม่ภายหลัง")
    return alerts_state(me)


@app.post("/api/alerts/test")
def test_alerts(me: str = Depends(device)):
    limit(f"push-test:{me}", 5)
    sub = store.get_alerts(me)
    if not sub or not sub["push"]:
        raise HTTPException(409, "ยังไม่ได้เปิดแจ้งเตือนในเครื่องนี้")
    names = " ".join(p["name"] for p in sub["places"])
    if not notify.send_push(store, me, sub["push"], "แจ้งเตือนใช้งานได้แล้ว", f"จะเตือนเมื่อมีเหตุอันตรายใกล้ {names}"):
        raise HTTPException(502, "ส่งแจ้งเตือนไม่สำเร็จ ลองปิดแล้วเปิดใหม่")
    return {"ok": True}


@app.post("/api/alerts/off")
def alerts_off(me: str = Depends(device)):
    store.drop_alerts(me)
    return alerts_state(me)


def _mail_page(text: str, form: str = "") -> HTMLResponse:
    return HTMLResponse('<!doctype html><html lang="th"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                        f'<title>CarePin</title><link rel="stylesheet" href="/app.css"><div class="pad"><h1>{text}</h1>{form}'
                        '<p style="padding-top:14px"><a href="/">เปิด CarePin</a></p></div></html>')


# ลิงก์ในอีเมลต้องกดปุ่มอีกครั้ง เพราะตัวสแกนอีเมลขององค์กรชอบเปิดลิงก์เองก่อนคนอ่าน
@app.get("/alerts/{action}")
def mail_link(action: Literal["confirm", "stop"]):
    yes = action == "confirm"
    return _mail_page("รับแจ้งเตือนทางอีเมล" if yes else "เลิกรับแจ้งเตือนทางอีเมล",
                      f'<form method="post"><button class="btn dark" style="margin-top:14px">{"ยืนยัน" if yes else "เลิกรับ"}</button></form>')


@app.post("/alerts/{action}")
def mail_action(action: Literal["confirm", "stop"], t: str):
    if not store.email_link(t, action == "confirm"):
        return _mail_page("ลิงก์นี้ใช้ไม่ได้แล้ว")
    return _mail_page("เปิดรับแจ้งเตือนแล้ว" if action == "confirm" else "เลิกรับแล้ว จะไม่ส่งอีเมลอีก")


@app.get("/api/staff/cases", dependencies=[Depends(staff)])
def staff_cases(closed: bool = False):
    return {"cases": [{k: v for k, v in c.items() if k != "reporter"} for c in store.staff_cases(closed)]}


@app.post("/api/staff/cases/{case_id}/status", dependencies=[Depends(staff)])
def staff_status(case_id: int, body: StatusIn, tasks: BackgroundTasks):
    if body.status == "IN_PROGRESS" and not body.team.strip():
        raise HTTPException(422, "ใส่ชื่อทีมก่อนรับเคส")
    try:
        case = store.set_status(case_id, body.status, body.team.strip())
    except ValueError as e:
        raise HTTPException(409, str(e))
    if not case:
        raise HTTPException(404, "ไม่พบเคสนี้")
    tasks.add_task(notify_homes)
    return {"ok": True}


@app.post("/api/staff/coupons", dependencies=[Depends(staff)])
def staff_coupon(body: CouponIn):
    codes = [c.strip()[:80] for c in body.codes if c.strip()]
    if not codes:
        raise HTTPException(422, "ใส่โค้ดอย่างน้อย 1 โค้ด")
    return {"id": store.add_coupon(body.title.strip(), body.provider.strip(), body.how_to_use.strip(), body.cost, body.expires_on, codes)}


@app.middleware("http")
async def headers(request: Request, call_next):
    res = await call_next(request)
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org https://server.arcgisonline.com; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
    if request.url.path.startswith("/api/"):
        res.headers["Cache-Control"] = "no-store"
    else:
        res.headers["Cache-Control"] = "no-cache"
    return res


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
