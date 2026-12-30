# CarePin: เพราะเราไม่เฉย

**ปักหมุดคนที่รัก เตือนภัยคนรอบตัว** สังคมจะรอด เมื่อเราไม่เฉย (เดิมชื่อ FloodVoice-Thai)

เว็บแอพโอเพนซอร์สที่ตอบคำถามเดียวให้เร็วที่สุด: **ตอนนี้รอบบ้านเรามีอะไรต้องระวังไหม**
รวมน้ำท่วม คลื่นสูง ไฟไหม้ รถชน พายุ ดินถล่ม ถนนมีปัญหา แผ่นดินไหว และฝุ่น PM2.5 ไว้หน้าเดียว ใครเห็นเหตุก็แจ้งได้โดยไม่ต้องสมัคร

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE) [![Python 3.10+](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)

<img src="docs/home.png" width="250" alt="หน้าแผนที่"> <img src="docs/alerts.png" width="250" alt="หน้าแจ้งเตือน"> <img src="docs/report.png" width="250" alt="หน้าแจ้งเหตุ">

## จุดเด่น: อยู่ไกลแค่ไหน ก็รู้เหตุที่บ้าน

ทำงานกรุงเทพฯ แต่พ่อแม่อยู่ต่างจังหวัดใช่ไหม ปัก **บ้านฉัน บ้านแม่ บ้านพ่อ บ้านแฟน บ้านน้า** ไว้พร้อมกัน เห็นทันทีว่าบ้านไหนต้องระวัง
แล้วเปิดเตือนได้ 2 ทาง

- **มือถือและเบราว์เซอร์** เด้งเตือนแม้ปิดหน้าเว็บ ไม่ต้องตั้งค่าเซิร์ฟเวอร์เพิ่ม แต่เว็บต้องเป็น https (iPhone ต้องเพิ่มแอพไปที่หน้าจอโฮมก่อน)
- **อีเมล** ผู้ดูแลใส่ `BASE_URL` และ `SMTP_...` ใน `.env` เมื่อพร้อม ช่องอีเมลจะขึ้นในแอพเอง

ระบบเตือนเฉพาะเหตุอันตรายที่มาจากเครื่องวัด หรือที่มีคนยืนยันแล้ว เรื่องเดิมไม่เตือนซ้ำใน 24 ชั่วโมง

## รู้ล่วงหน้า 7 วัน

แต่ละบ้านบอกด้วยว่าฝนใน 7 วันข้างหน้าหนักผิดปกติไหม เทียบกับสถิติปี 2010-2025 ของพื้นที่นั้นเอง และเตือนน้ำทะเลหนุนใน 23 จังหวัดชายฝั่ง
ทดสอบย้อนหลังล่วงหน้า 1 วัน จับฝนหนักมากได้ราว 70% และเตือนเกินจริงราว 48% (เทียบข้อมูล ERA5 ไม่ใช่มาตรวัดฝนจริง) จึงแสดงในแอพอย่างเดียว ไม่เด้งเตือน

## ต่างจากแอพอื่นยังไง

- **สรุปเป็นประโยคเดียว** บอกว่ามีอะไร ห่างกี่กิโล ควรทำอะไร ไม่ต้องอ่านแผนที่เอง
- **แจ้งด้วยการพูดหรือพิมพ์ประโยคเดียว** ระบบแยกชนิดเหตุ ความแรง สิ่งที่ต้องการ และเบอร์ให้
- **ใช้ได้ตอนเน็ตหลุด** เบอร์ฉุกเฉินเปิดได้ และเหตุที่แจ้งไว้จะส่งเองเมื่อเน็ตกลับมาและเปิดหน้าเว็บอยู่
- **คนในพื้นที่ช่วยยืนยัน** กด "ยังมีอยู่" หรือ "จบแล้ว" เหตุเก่าจึงไม่ค้างบนแผนที่
- **รู้ระดับน้ำใกล้บ้าน** สถานีวัดราว 600 จุดทั่วประเทศ บอกว่าต่ำกว่าตลิ่งกี่เมตร กำลังขึ้นหรือลง พร้อมเขื่อนใหญ่กว่า 30 แห่ง
- **รู้โรงพยาบาลใกล้บ้าน** กดนำทางได้ทันที และเปิดดูได้ตอนไม่มีเน็ต
- **มีหน้าทีมกู้ภัย** รับเคส นำทาง ปิดเคส กันสองทีมไปซ้ำที่เดียวกัน

## เปิดใช้ใน 1 นาที (ไม่ต้องมี API key)

```bash
git clone https://github.com/sufarwee/FloodVoice-Thai.git
cd FloodVoice-Thai
docker compose up -d --build
```

ไม่มี Docker ก็ใช้ Python ได้:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-web.txt
python main.py --web
```

- หน้าคนทั่วไป: http://localhost:8000
- หน้าทีมกู้ภัย: http://localhost:8000/staff.html

รหัสทีมตั้งที่ `STAFF_KEY` ใน `.env` ถ้าไม่ตั้ง ระบบจะสุ่มและพิมพ์ให้ตอนเปิด (ดูด้วย `docker compose logs web`)

### เปิดให้คนอื่นใช้จริง

1. **ต้องเป็น https** ไม่อย่างนั้นมือถือจะไม่ให้ใช้ตำแหน่งและไมโครโฟน ลองเร็วๆ ได้ด้วย `cloudflared tunnel --url http://localhost:8000`
2. **ตั้ง `STAFF_KEY` ให้ยาวและเดายาก** หน้านั้นมีเบอร์และที่อยู่ของผู้ขอความช่วยเหลือ
3. **ต้องมีทีมเฝ้าหน้ากู้ภัยจริง** ถ้าไม่มีคนรับเคส อย่าประชาสัมพันธ์ว่าเป็นช่องทางขอความช่วยเหลือ
4. แผนที่ใช้เซิร์ฟเวอร์ฟรีของ OpenStreetMap ถ้าคนใช้เยอะให้เปลี่ยนไปใช้ผู้ให้บริการแผนที่ของตัวเอง

> [!WARNING]
> CarePin ไม่ใช่ระบบแจ้งเตือนทางการและไม่แทนการโทร ถ้ามีอันตรายให้โทร 1784, 1669, 199 หรือ 191 ก่อนเสมอ

## ข้อมูลมาจากไหน

ดึงใหม่ทุก 10 นาที แหล่งไหนล่ม แอพจะบอกผู้ใช้ตรงๆ และตัดค่าจากสถานีที่เสียหรือเก่าเกิน 6 ชั่วโมงทิ้ง

- ภาพดาวเทียม: Esri World Imagery (ตรวจเงื่อนไขการใช้ก่อนทำเชิงพาณิชย์)
- โรงพยาบาล: © ผู้ร่วมสร้าง OpenStreetMap สัญญาอนุญาต ODbL (อาจไม่ครบทุกแห่ง)
- น้ำในแม่น้ำ เขื่อน และฝน: [คลังข้อมูลน้ำแห่งชาติ](https://www.thaiwater.net)
- อุบัติเหตุและถนน: [Longdo Traffic / iTIC](https://traffic.longdo.com)
- จุดความร้อนจากดาวเทียม: [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov)
- พยากรณ์คลื่น ฝน และน้ำทะเลหนุน (ฝนกับน้ำทะเลหนุนอัปเดตทุก 3 ชั่วโมง): [Open-Meteo](https://open-meteo.com) (ฟรีสำหรับงานไม่แสวงกำไร)
- ฝุ่น PM2.5: [GISTDA เช็คฝุ่น](https://pm25.gistda.or.th)
- แผ่นดินไหว: [USGS](https://earthquake.usgs.gov)

## แต้มและคูปอง

- แจ้งเหตุที่ทีมยืนยันว่าจริงได้ 10 แต้ม ช่วยยืนยันได้ 2 แต้ม แจ้งเท็จไม่ได้แต้ม
- ผู้ดูแลเพิ่มคูปองได้ที่หน้าทีม โดยใช้โค้ดจริงที่ได้จากร้านหรือหน่วยงาน หนึ่งโค้ดใช้ได้คนเดียว
- หน้าแต้มรวมลิงก์สิทธิที่หลายคนมีอยู่แล้วแต่ไม่ได้ใช้ แก้รายการได้ที่ `src/web/static/perks.json`

## ความเป็นส่วนตัว

- ไม่ต้องสมัคร บ้านที่ปักไว้เก็บในเครื่องของผู้ใช้ ถ้าเปิดแจ้งเตือนจะเก็บบนเซิร์ฟเวอร์ด้วย และลบทันทีเมื่อปิด
- เบอร์ จำนวนคน และรายละเอียดของผู้ขอความช่วยเหลือเห็นเฉพาะทีม คนทั่วไปเห็นตำแหน่งโดยประมาณราว 1 กม.
- ข้อความประมวลผลในเครื่องเซิร์ฟเวอร์เป็นค่าเริ่มต้น ถ้าตั้ง `ALLOW_CLOUD_AI=true` พร้อมใส่ key ข้อความจะถูกส่งไป Gemini หรือ OpenAI โดยปิดเบอร์โทรในข้อความก่อน
- ปุ่มพูดใช้ระบบแปลงเสียงของเบราว์เซอร์ ซึ่งบางตัวส่งเสียงไปที่ผู้ผลิตเบราว์เซอร์

## ตัวสแกนโซเชียล (สำหรับทีมที่ต้องการเพิ่ม)

อ่านข่าวจากสำนักข่าว 7 แห่งได้เลยโดยไม่ต้องมี key ถ้าใส่ key เพิ่มจะค้น YouTube, Facebook, Instagram, TikTok และ X ด้วย แล้วส่งเคสเข้าหน้าทีม
ข่าวและข้อความที่ยังไม่มีคนยืนยันจะไม่ส่งเข้า Google Sheets, Telegram หรือ LINE เอง

```bash
cp .env.example .env
docker compose --profile scan up -d --build
```

หรือใช้ Python (ต้องมี `ffmpeg`): `pip install -r requirements.txt` แล้ว `python main.py --scan`

ค้นครั้งเดียวไม่บันทึก: `python main.py --search "น้ำท่วม หาดใหญ่"`

คำสั่งทดสอบ: `python main.py --test-text "รถชนกันสองคัน มีคนเจ็บ โคราช"` และ `python main.py --test-url <ลิงก์คลิป>`
จังหวัดและคำค้นแก้ได้ที่ `keywords.json`

| ตัวแปรในไฟล์ `.env` | หน้าที่การทำงาน | แหล่งที่มา / วิธีขอรับ |
| :--- | :--- | :--- |
| **`GEMINI_API_KEY`**<br>`⭐ แนะนำเป็นหลัก (ฟรี)` | วิเคราะห์ข้อความ แคปชัน เสียงพูดภาษาไทย และจัดระดับน้ำ | ขอฟรีได้ที่ [Google AI Studio](https://aistudio.google.com/) *(ไม่ต้องใช้บัตรเครดิต)* |
| **`WHISPER_MODE`**<br>`("api" หรือ "local")` | เลือกระบบถอดเสียง: `local` (Mac Whisper ฟรีในเครื่อง) หรือ `api` (OpenAI Whisper) | กำหนดใน `.env` (ค่าเริ่มต้น: `api`) |
| **`LOCAL_WHISPER_MODEL`**<br>`(ค่าเริ่มต้น: "base")` | ขนาดโมเดล Local Mac Whisper: `tiny`, `base`, `small`, `medium` | โหลดอัตโนมัติเมื่อตั้งโหมด `local` |
| **`OPENAI_API_KEY`**<br>`(เมื่อใช้ Whisper API)` | ถอดเสียงด้วย OpenAI Whisper-1 และโมเดล GPT-4o-mini | ขอรับได้ที่ [OpenAI API Keys](https://platform.openai.com/api-keys) |
| **`DEFAULT_AI_PROVIDER`**<br>`(ค่าเริ่มต้น: gemini)` | เลือกว่าจะใช้ระบบวิเคราะห์ตัวใดเป็นหลัก (`gemini` หรือ `openai`) | กำหนดในไฟล์ `.env` ได้เลย |
| **`GOOGLE_SHEET_ID`**<br>`(แนะนำสำหรับกู้ภัย)` | รหัส Spreadsheet สำหรับส่งข้อมูลอัปเดตลงตาราง Real-time | ดูรหัสจาก URL ของ Google Sheet ที่สร้างไว้ |
| **`GOOGLE_SERVICE_ACCOUNT_FILE`**<br>`(เมื่อใช้ Google Sheets)` | ไฟล์ Key สิทธิ์การเข้าถึง (`service_account.json`) | สร้าง Service Account ใน Google Cloud Console แล้วแชร์ Sheet ให้บอท |
| **`TELEGRAM_BOT_TOKEN`**<br>`(ทางเลือกแจ้งเตือน)` | โทเคนบอทสำหรับยิงแจ้งเตือนเคสฉุกเฉิน | คุยกับ [@BotFather](https://t.me/BotFather) ใน Telegram พิมพ์ `/newbot` |
| **`TELEGRAM_CHAT_ID`**<br>`(ทางเลือกแจ้งเตือน)` | ID ห้องแชตหรือกลุ่มกู้ภัยที่ต้องการรับแจ้งเตือน | ดึงบอทเข้ากลุ่ม แล้วเช็ก ID ผ่านคำสั่งบอท |
| `LINE_CHANNEL_ACCESS_TOKEN` และ `LINE_TO_ID` | แจ้งเตือนเข้ากลุ่ม LINE | LINE Developers Console (Messaging API) |
| **`YOUTUBE_API_KEY`**<br>`(ทางเลือก)` | ค้นหา Live Stream และคลิปน้ำท่วมบน YouTube | เปิดใช้ YouTube Data API v3 ฟรี *(ถ้าไม่ใส่ ตัวสแกนจะข้าม YouTube)* |
| **`APIFY_TOKEN`**<br>`(สำหรับ FB, IG, TikTok, X)` | ดึงโพสต์และฟีดจาก Social Media 4 แพลตฟอร์ม | รับโทเคนฟรีได้จาก [Apify.com](https://apify.com/) *(มีฟรีเครดิต $5 ทุกเดือน)* |

## อัปเกรดจาก 1.x

- ฐานข้อมูลเดิมใช้ต่อได้ ระบบเพิ่มคอลัมน์ให้เอง
- `docker compose up` เปิดเว็บแทนตัวสแกน ถ้าต้องการตัวสแกนให้ใส่ `--profile scan`
- ใช้ Gemini หรือ OpenAI ต่อ ต้องเพิ่ม `ALLOW_CLOUD_AI=true` เพราะตอนนี้ปิดเป็นค่าเริ่มต้น
- LINE Notify ปิดบริการแล้ว เปลี่ยนจาก `LINE_NOTIFY_TOKEN` เป็น `LINE_CHANNEL_ACCESS_TOKEN` กับ `LINE_TO_ID`

## พัฒนาต่อ

`pip install -r requirements.txt` แล้ว `pytest` ชนิดภัยทั้งหมดอยู่ที่ `src/hazards.py` แหล่งข้อมูลอยู่ที่ `src/web/feeds.py`

## English

CarePin (formerly FloodVoice) is a Thai web app showing nearby floods, high waves, fires, crashes and other hazards from open data and public reports. It needs no API key: run `docker compose up -d --build` and open http://localhost:8000. Pin several homes and get push or email alerts when something dangerous happens near any of them. It includes a rescue-team case board, offline reporting and a coupon reward system. An optional scanner finds distress posts on social media.

## ผู้พัฒนา

Sufarwee Dunyamat (SufarweeDeDev) — Full Stack Developer, SEO Expert, SEM Specialist, DevOps — https://github.com/sufarwee — sufarwee@gmail.com

## สัญญาอนุญาต (License)

โปรเจกต์นี้เผยแพร่ภายใต้สัญญาอนุญาต [MIT License](LICENSE) ทุกคนสามารถนำไปใช้งาน แจกจ่าย และพัฒนาต่อยอดเพื่อสาธารณประโยชน์ได้อย่างอิสระ แม้จะเป็นตัวเริ่มต้น ก็หวังว่าจะเป็นประโยชน์นะครับ 




<div align="center">

⭐ ร่วมสนับสนุนและกระจายเครื่องมือนี้สู่อาสาสมัคร
Help Others Discover & Deploy This Repository

หากโปรเจกต์นี้มีประโยชน์ต่อการช่วยเหลือผู้ประสบภัยน้ำท่วมหรือชุมชนของคุณ:  
*If this repository is useful for local flood response or your community:*

⭐ กด Star ให้โปรเจกต์ · 🔗 แชร์ต่อทีมกู้ภัยและจิตอาสา · 🍴 Fork ไปรัน Node ประจำพื้นที่**  
⭐ Star the repository · 🔗 Share it with rescue teams · 🍴 Fork to build your local node*

<br/>

[![Star](https://img.shields.io/badge/⭐_STAR-THIS_REPOSITORY-f59e0b?style=for-the-badge)](https://github.com/sufarwee/FloodVoice-Thai)
[![Fork](https://img.shields.io/badge/🍴_FORK-REPOSITORY-10b981?style=for-the-badge)](https://github.com/sufarwee/FloodVoice-Thai/fork)
[![Share on Facebook](https://img.shields.io/badge/SHARE-ON_FACEBOOK-1877f2?style=for-the-badge&logo=facebook&logoColor=white)](https://www.facebook.com/sharer/sharer.php?u=https://github.com/sufarwee/FloodVoice-Thai)
[![Share on X](https://img.shields.io/badge/SHARE-ON_X-000000?style=for-the-badge&logo=x&logoColor=white)](https://twitter.com/intent/tweet?text=FloodVoice-Thai%20ระบบ%20Open-source%20AI%20ตรวจจับสัญญาณขอความช่วยเหลือน้ำท่วมจากคลิป%20Social%20Media%20&url=https://github.com/sufarwee/FloodVoice-Thai)

<br/>

> **รู้จักนักพัฒนา มูลนิธิกู้ภัย หรือศูนย์บรรเทาสาธารณภัยในพื้นที่หรือไม่?**  
> ร่วมแชร์ลิงก์คลังโค้ดนี้ เพื่อช่วยเพิ่มจุดเฝ้าระวังและส่งต่อข้อมูลพิกัดผู้เดือดร้อนให้ครอบคลุมทุกจังหวัดทั่วไทย  
> *Know a developer, rescue foundation, or disaster response team in Thailand? Send them this repository to help expand monitoring coverage across flood-affected provinces.*

<br/>

ฟังเสียงผู้ประสบภัย • ระบุพิกัดด่วน • ร่วมส่งต่อความช่วยเหลือ
Listen to Voices • Locate Distress • Save Lives

**Open Flood Intelligence for Community Resilience in Thailand**

ร่วมพัฒนาหรือแจ้งประสานงาน : Sufarwee@gmail.com · [เปิด Issue บน GitHub](https://github.com/sufarwee/FloodVoice-Thai/issues) ·


</div>

