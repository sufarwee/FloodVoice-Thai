import json
import urllib.request
from typing import Dict, Any, Optional
from config import LINE_CHANNEL_ACCESS_TOKEN, LINE_TO_ID
from src.hazards import label

class LineExporter:
    """Exporter สำหรับยิงการ์ดแจ้งเตือนเหตุฉุกเฉินเข้า LINE Group / LINE Official Account"""
    
    def __init__(self, channel_access_token: Optional[str] = None, to_id: Optional[str] = None):
        self.channel_access_token = channel_access_token or LINE_CHANNEL_ACCESS_TOKEN
        self.to_id = to_id or LINE_TO_ID

    def send_flex_message(self, to_id: str, case_data: Dict[str, Any]) -> bool:
        """ส่งการ์ดแจ้งเตือนเหตุฉุกเฉิน Flex Message ผ่าน LINE Messaging API"""
        if not self.channel_access_token:
            print("LineExporter: LINE_CHANNEL_ACCESS_TOKEN is missing.")
            return False

        url = "https://api.line.me/v2/bot/message/push"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.channel_access_token}"
        }

        urgency = case_data.get("urgency_level") or "HIGH"
        urgency_color = "#C00000" if urgency == "CRITICAL" else "#B45309"
        loc = case_data.get("location") or {}
        area = " ".join(filter(None, (loc.get(k) for k in ("subdistrict", "district", "province")))) or "ดูตำแหน่งจากปุ่มด้านล่าง"
        # LINE ไม่รับ uri ที่ไม่ใช่ http ส่วนเคสจากเว็บมี source_url เป็น web:... จึงเปิดแผนที่แทน
        if case_data.get("lat") is not None:
            link = {"type": "uri", "label": "เปิดแผนที่", "uri": f"https://www.google.com/maps?q={case_data['lat']},{case_data['lon']}"}
        else:
            link = {"type": "uri", "label": "ดูโพสต์ต้นทาง", "uri": case_data["source_url"]}
        
        flex_contents = {
            "type": "bubble",
            "header": {
                "type": "box",
                "layout": "vertical",
                "backgroundColor": urgency_color,
                "contents": [
                    {
                        "type": "text",
                        "text": f"{label(case_data.get('hazard_type'))} ({urgency})",
                        "weight": "bold",
                        "color": "#FFFFFF",
                        "size": "md"
                    }
                ]
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "contents": [
                    {
                        "type": "text",
                        "text": f"📍 {area}",
                        "weight": "bold",
                        "size": "md"
                    },
                    {
                        "type": "text",
                        "text": f"🏠 จุดสังเกต: {loc.get('landmark_detail') or 'ไม่ระบุ'}",
                        "wrap": True,
                        "size": "sm"
                    },
                    {
                        "type": "text",
                        "text": f"🆘 ต้องการ: {', '.join(case_data.get('needs') or []) or 'ไม่ระบุ'}",
                        "wrap": True,
                        "color": "#D9534F",
                        "size": "sm"
                    },
                    {
                        "type": "text",
                        "text": f"📞 ติดต่อ: {case_data.get('contact_info') or 'ไม่ระบุ'}",
                        "size": "sm"
                    }
                ]
            },
            "footer": {
                "type": "box",
                "layout": "horizontal",
                "contents": [
                    {
                        "type": "button",
                        "action": link,
                        "style": "link",
                        "size": "sm"
                    }
                ]
            }
        }

        payload = {
            "to": to_id,
            "messages": [
                {
                    "type": "flex",
                    "altText": f"แจ้งเหตุ{label(case_data.get('hazard_type'))}: {area}",
                    "contents": flex_contents
                }
            ]
        }

        try:
            req_data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as response:
                return response.status == 200
        except Exception as e:
            print(f"LineExporter error (Flex Message): {e}")
            return False
