# Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps — https://github.com/sufarwee — sufarwee@gmail.com
"""ปิดบังเบอร์โทรก่อนแสดงผลหรือส่งออกนอกเครื่อง (ต้นฉบับอยู่ใน SQLite ในเครื่องเท่านั้น)"""
import re

# 0x-xxx-xxxx / 0xx-xxx-xxxx / +66 รวมเลขไทย คั่นด้วยเว้นวรรค จุด หรือขีดได้ ไม่จับเลขกลาง URL
PHONE_PATTERN = re.compile(r"(?<![0-9A-Za-z_/=])(?:\+66|[0๐])(?:[ .\-]?\d){8,9}(?!\d)")

def mask_phones(text: str) -> str:
    return PHONE_PATTERN.sub("[เบอร์โทร]", text or "")

def find_phones(text: str) -> str:
    return ", ".join(dict.fromkeys(PHONE_PATTERN.findall(text or "")))
