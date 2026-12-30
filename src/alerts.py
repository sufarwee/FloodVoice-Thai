# Sufarwee Dunyamat (SufarweeDeDev) — https://github.com/sufarwee — sufarwee@gmail.com
"""ส่งเคสเข้ากลุ่มทีมกู้ภัยทุกช่องทางที่ตั้งค่าไว้ ใช้ร่วมกันทั้งตัวสแกนและเว็บ"""
from typing import Any, Dict, List

from src.exporters.line_bot import LineExporter
from src.exporters.telegram import TelegramDispatcher


def send_alerts(case: Dict[str, Any]) -> List[str]:
    """คืนชื่อช่องทางที่ส่งสำเร็จ"""
    sent = []
    if TelegramDispatcher().send_alert(case):
        sent.append("Telegram")
    line = LineExporter()
    if line.channel_access_token and line.to_id and line.send_flex_message(line.to_id, case):
        sent.append("LINE")
    return sent
