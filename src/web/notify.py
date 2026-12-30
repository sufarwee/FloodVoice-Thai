# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps
# https://github.com/sufarwee — sufarwee@gmail.com
"""แจ้งเตือนเหตุอันตรายใกล้บ้านที่ผู้ใช้ปักไว้ ผ่าน Web Push (มือถือและเบราว์เซอร์) และอีเมล"""
import base64
import json
import smtplib
import threading
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat, load_der_private_key
from pywebpush import WebPushException, webpush

from config import BASE_URL, SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER
from database.local_store import CONFIRMS_NEEDED, LocalStore, distance_km

# มาตรฐาน push บังคับให้บอกผู้ดูแล และรับเฉพาะ https://โดเมน ที่ไม่มี path หรือพอร์ต
CONTACT = f"https://{urlparse(BASE_URL).hostname}" if BASE_URL.startswith("https://") else "https://github.com"
EMAIL_ON = bool(SMTP_HOST and SMTP_FROM and BASE_URL)
# เซิร์ฟเวอร์ต้องยิงไปที่อยู่ที่เบราว์เซอร์ส่งมา จึงรับเฉพาะบริการ push จริง กันคนหลอกให้ยิงเข้าเครือข่ายภายใน
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "push.apple.com", "notify.windows.com")
# รถชนและถนนเกิดทุกวันและคนอยู่ไกลทำอะไรไม่ได้ จึงไม่เด้งเตือน แต่ยังเห็นในแอพ
QUIET = {"crash", "road"}
_lock = threading.Lock()


def allowed_push(endpoint: str) -> bool:
    u = urlparse(endpoint)
    host = u.hostname or ""
    return u.scheme == "https" and u.port in (None, 443) and any(host == h or host.endswith("." + h) for h in PUSH_HOSTS)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def vapid(store: LocalStore) -> Tuple[str, str]:
    """คืน (กุญแจลับ, กุญแจสาธารณะ) สร้างครั้งแรกแล้วเก็บไว้ ถ้ากุญแจเปลี่ยน ทุกเครื่องต้องเปิดแจ้งเตือนใหม่"""
    key = ec.generate_private_key(ec.SECP256R1())
    private = store.setting("vapid", _b64(key.private_bytes(Encoding.DER, PrivateFormat.PKCS8, NoEncryption())))
    key = load_der_private_key(base64.urlsafe_b64decode(private + "=" * (-len(private) % 4)), None)
    return private, _b64(key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint))


def worth_waking(e: Dict[str, Any]) -> bool:
    if e["level"] not in ("HIGH", "CRITICAL") or e["hazard"] in QUIET or e.get("need_help"):
        return False
    # รายงานจากคนทั่วไปต้องมีทีมหรือเพื่อนบ้านยืนยันก่อน กันคนแกล้งแจ้งให้ทุกบ้านตกใจ
    return e["kind"] == "sensor" or e["verified"] or e["still"] >= CONFIRMS_NEEDED


def matches(sub: Dict[str, Any], events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for p in sub["places"]:
        for e in events:
            d = distance_km(p["lat"], p["lon"], e["lat"], e["lon"])
            reach = {"quake": 300, "air": 40}.get(e["hazard"], sub["radius"])
            if d <= reach:
                out.append({"key": f"{p['name']}|{e['id']}|{e['level']}", "place": p["name"], "km": d, "event": e})
    return sorted(out, key=lambda m: (m["event"]["level"] != "CRITICAL", m["km"]))


def send_push(store: LocalStore, device: str, push: Dict[str, Any], title: str, body: str) -> bool:
    try:
        webpush(push, json.dumps({"title": title, "body": body}, ensure_ascii=False), vapid_private_key=vapid(store)[0],
                vapid_claims={"sub": CONTACT}, ttl=6 * 3600, timeout=15, headers={"Urgency": "high"})
        return True
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            store.save_alerts(device, push=None)  # ผู้ใช้ปิดแจ้งเตือนหรือล้างเบราว์เซอร์ไปแล้ว
        else:
            print(f"[push] {e.message}")
    except (requests.RequestException, ValueError) as e:
        print(f"[push] {type(e).__name__}: {e}")
    return False


def send_email(to: str, subject: str, body: str) -> bool:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = SMTP_FROM, to, " ".join(subject.split())
    msg.set_content(body)
    try:
        with (smtplib.SMTP_SSL if SMTP_PORT == 465 else smtplib.SMTP)(SMTP_HOST, SMTP_PORT, timeout=20) as s:
            if SMTP_PORT != 465:
                s.starttls()
            if SMTP_USER:
                s.login(SMTP_USER, SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as e:
        print(f"[email] {type(e).__name__}: {e}")
        return False


def send_confirm(to: str, token: str) -> bool:
    return send_email(to, "ยืนยันรับแจ้งเตือน CarePin", "กดลิงก์นี้เพื่อเริ่มรับแจ้งเตือนเหตุใกล้บ้านที่ปักไว้\n"
                      f"{BASE_URL}/alerts/confirm?t={token}\n\nถ้าคุณไม่ได้ขอ ไม่ต้องทำอะไร เราจะไม่ส่งอีก")


def _notify_one(store: LocalStore, sub: Dict[str, Any], events: List[Dict[str, Any]]) -> None:
    new = store.unsent(sub["device"], matches(sub, events))
    if not new:
        return
    top, more = new[0], len(new) - 1
    title = f"{top['place']}: {top['event']['title']}"
    body = f"ห่าง {top['km']:.1f} กม. {top['event']['detail']}" + (f" และอีก {more} เรื่อง" if more else "")
    ok = bool(sub["push"]) and send_push(store, sub["device"], sub["push"], title, body)
    if EMAIL_ON and sub["email"] and sub["email_ok"]:
        lines = "\n".join(f"- {m['place']}: {m['event']['title']} ห่าง {m['km']:.1f} กม. {m['event']['detail']} ({m['event']['source']})" for m in new[:20])
        ok = send_email(sub["email"], title, f"{lines}\n\nดูล่าสุด: {BASE_URL}\nเหตุอันตรายโทร 1784 หรือ 1669\nเลิกรับ: {BASE_URL}/alerts/stop?t={sub['token']}") or ok
    if ok:  # ส่งไม่ผ่านจะไม่บันทึก รอบหน้าจึงลองใหม่
        store.mark_sent(sub["device"], [m["key"] for m in new])


def run(store: LocalStore, events: List[Dict[str, Any]]) -> None:
    """เรียกหลังข้อมูลอัปเดต ล็อกกันสองรอบส่งซ้ำพร้อมกัน"""
    events = [e for e in events if worth_waking(e)]
    if not events:
        return
    with _lock, ThreadPoolExecutor(16) as pool:
        for job in [pool.submit(_notify_one, store, s, events) for s in store.alert_subs()]:
            try:
                job.result()
            except Exception as e:  # คนเดียวพังต้องไม่ทำให้คนอื่นไม่ได้รับเตือน
                print(f"[notify] {type(e).__name__}: {e}")
