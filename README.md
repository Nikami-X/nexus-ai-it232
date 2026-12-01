# NEXUS AI (v15) — Smart Meeting Minutes & Action Item Extractor

เว็บแอปพลิเคชัน **Python + Streamlit** สำหรับโครงงานวิชา **IT232 Artificial Intelligence for Information Technology**
ช่วยถอดความเสียงและวิดีโอการประชุม (รองรับไฟล์ในเครื่องและลิงก์ออนไลน์ YouTube / Google Drive), สรุปประเด็นสำคัญ, สกัด Action Items ที่แก้ไขได้, ถาม-ตอบย้อนหลังด้วย Ask AI, ส่งออกรายงาน (`.md` / `.csv` / Slack / Email) พร้อมระบบสมาชิก (Register/Login) และบันทึกประวัติการประชุมด้วย SQLite (`nexus_ai.db`)

## 1. วิธีติดตั้งและรันในเครื่อง (Local Setup)

1. แตกไฟล์ ZIP ลงในโฟลเดอร์โปรเจกต์ เช่น `nexus-ai-v15`
2. ติดตั้งไลบรารีที่จำเป็น:
   ```bash
   pip install -r requirements.txt
   ```
   *(บน Windows หากใช้ `pip` ไม่ได้ ให้ใช้ `python -m pip install -r requirements.txt`)*
3. สร้างไฟล์ `.streamlit/secrets.toml` แล้ววาง **Gemini API Key** ของคุณ (และ Slack Webhook URL หากใช้งาน):
   ```toml
   GEMINI_API_KEY = "AIza...หรือ_AQ..."
   SLACK_WEBHOOK_URL = ""
   ```
4. สั่งรันหน้าเว็บ:
   ```bash
   streamlit run app.py
   ```
   *(บน Windows ใช้ `python -m streamlit run app.py`)*
5. เปิดเบราว์เซอร์ที่ `http://localhost:8501` — ระบบจะสร้างไฟล์ฐานข้อมูล `nexus_ai.db` ให้อัตโนมัติเมื่อรันครั้งแรก

## 2. วิธี Deploy ขึ้น Streamlit Community Cloud

1. อัปโหลดโค้ดขึ้น GitHub Repository (ไฟล์ `.gitignore` จะป้องกันไม่ให้ `.streamlit/secrets.toml` และ `*.db` ถูกอัปโหลดขึ้น GitHub โดยอัตโนมัติ)
2. เข้า [share.streamlit.io](https://share.streamlit.io/) แล้วกด **Create app** เลือก Repository และตั้ง Main file path เป็น `app.py`
3. กด **Advanced settings** (หรือ **App settings → Secrets** หลัง Deploy) แล้ววาง Secrets:
   ```toml
   GEMINI_API_KEY = "วางคีย์ Gemini ของคุณตรงนี้"
   SLACK_WEBHOOK_URL = ""
   ```
4. กด **Save** และ **Deploy**

> **หมายเหตุเรื่องฐานข้อมูลบน Streamlit Community Cloud:** ระบบจัดเก็บประวัติในไฟล์ SQLite (`nexus_ai.db`) ซึ่งทำงานได้ทันทีในเครื่องและระหว่างที่เซิร์ฟเวอร์ทำงานอยู่ หากแอปบน Cloud ถูกรีสตาร์ทคอนเทนเนอร์ ข้อมูล SQLite ในเครื่องเซิร์ฟเวอร์ชั่วคราวอาจถูกรีเซ็ตได้
