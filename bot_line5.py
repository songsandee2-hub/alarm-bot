from flask import Flask, request, abort
from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import (
    MessageEvent, TextMessage, TextSendMessage, 
    TemplateSendMessage, ButtonsTemplate, MessageAction,
    QuickReply, QuickReplyButton
)
import pandas as pd
import os

app = Flask(__name__)

# ==========================================
# 1. Config & Setup
# ==========================================
CHANNEL_ACCESS_TOKEN = 'ULHRw/OOKNJs54/OmrlHcoxpL9X+wetQSdL6GjbB6qKDmsXAziCGOQ4NfydNWopoive2xEAOzeeXroXtU8WEWkuy/6OWfHO0MBFJGH7pIvJNXYIMP1xKrGayWrBfF2KUtM50mauEzflUqw1Ql7BmCAdB04t89/1O/w1cDnyilFU='
CHANNEL_SECRET = 'c7b41fade60bc0c9a4c6d4405377046b'

line_bot_api = LineBotApi(CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

ZONE_CONFIG = {
    "02": "Sheet1", 
    "03": "Sheet2"
}

user_sessions = {}

# ==========================================
# 2. โหลดข้อมูล (Clean Format)
# ==========================================
def clean_id_format(val):
    try:
        s = str(val).strip()
        if '.' in s: s = s.split('.')[0]
        if s.isdigit(): return s.zfill(4)
        return s
    except:
        return str(val)

def load_data():
    filename = 'TestAlarm 5.xlsx'
    paths = [
        os.path.join(os.getcwd(), filename),
        os.path.join(os.path.expanduser("~"), 'Downloads', filename),
        r'C:\Users\USER\Downloads\TestAlarm 5.xlsx'
    ]
    
    final_path = ""
    for p in paths:
        if os.path.exists(p):
            final_path = p
            break
            
    if not final_path:
        print(f"❌ ไม่พบไฟล์ '{filename}'")
        return {}

    try:
        print(f"📂 โหลดไฟล์จาก: {final_path}")
        all_sheets = pd.read_excel(final_path, sheet_name=None, dtype=str)
        
        for name, df in all_sheets.items():
            df.columns = df.columns.str.strip()
            col_name = 'Alarm_ID'
            if col_name not in df.columns:
                for c in df.columns:
                    if 'Alarm' in c and 'ID' in c:
                        col_name = c
                        break
            
            if col_name in df.columns:
                df.rename(columns={col_name: 'Alarm_ID'}, inplace=True)
                df['Alarm_ID'] = df['Alarm_ID'].apply(clean_id_format)
                print(f"   ✅ Sheet '{name}': พร้อมใช้งาน ({len(df)} รายการ)")
            else:
                print(f"   ⚠️ Sheet '{name}': ไม่พบคอลัมน์ Alarm_ID")

        return all_sheets
    except Exception as e:
        print(f"❌ Error โหลดไฟล์: {e}")
        return {}

sheets_data = load_data()

# ==========================================
# 3. ฟังก์ชันตอบกลับ
# ==========================================
def send_alarm_details(reply_token, sheet_name, alarm_id, machine_filter=None):
    df = sheets_data.get(sheet_name)
    matches = df[df['Alarm_ID'] == alarm_id]

    if machine_filter and machine_filter != "ดูทั้งหมด":
        matches = matches[matches['Machine'] == machine_filter]

    msg_text = ""
    for index, row in matches.iterrows():
        row = row.fillna("-")
        machine = row.get('Machine', '-')
        desc = row.get('Description ไทย', row.get('Description', '-'))
        info = row.get('Info ไทย', row.get('Info', '-'))
        raw_inst = str(row.get('Instruction คู่มือการแก้ ไทย', row.get('Instruction', '-')))
        inst = raw_inst.split('\n')[0]
        msg_text += f"📍 เครื่อง: {machine}\n🚨 อาการ: {desc}\n📋 สาเหตุ: {info}\n🔧 แก้ไข: {inst}\n----------------\n"

    line_bot_api.reply_message(reply_token, TextSendMessage(text=msg_text.strip()))

# ==========================================
# 4. Webhook & Logic
# ==========================================
@app.route("/callback", methods=['POST'])
def callback():
    signature = request.headers['X-Line-Signature']
    body = request.get_data(as_text=True)
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)
    except:
        abort(500)
    return 'OK'

@handler.add(MessageEvent, message=TextMessage)
def handle_message(event):
    user_msg = event.message.text.strip()
    user_id = event.source.user_id
    
    print(f"\n📩 ข้อความเข้า: {user_msg}")

    # ==========================================
    # 🔥 ส่วนที่เพิ่มใหม่: ทักทาย (Greetings)
    # ==========================================
    greeting_words = ["hi", "สวัสดี", "hello", "ทักทาย", "ดีครับ", "ดีค่ะ", "เริ่ม"]
    # เช็คว่าข้อความมีคำทักทายหรือไม่ (แปลงเป็นตัวพิมพ์เล็กก่อนเช็ค)
    if any(word == user_msg.lower() for word in greeting_words):
        welcome_msg = (
            "🤖 **Alarm Test ยินดีต้อนรับครับ!**\n\n"
            "🔍 **วิธีใช้งาน:**\n"
            "พิมพ์รหัสโซน 2 หลัก ตามด้วยรหัส Alarm 4 หลัก\n\n"
            "✅ **ตัวอย่าง Zone 2** (Filler)\n"
            "พิมพ์: `021001`\n\n"
            "✅ **ตัวอย่าง Zone 3** (Pasteurizer)\n"
            "พิมพ์: `031027`\n\n"
            "👇 ลองพิมพ์รหัส หรือพิมพ์คำว่า **'เมนู'** ได้เลยครับ"
        )
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=welcome_msg))
        return

    # --- ส่วนเดิม: เมนูและวิธีใช้ ---
    if user_msg.lower() in ["เมนู", "menu", "help"]:
        buttons = TemplateSendMessage(
            alt_text='Main Menu',
            template=ButtonsTemplate(
                title='เมนูหลัก',
                text='เลือกโซนหรือดูวิธีใช้งาน',
                actions=[
                    MessageAction(label='🏭 Zone 2 (พิมพ์ 02...)', text='วิธีใช้ Zone 2'),
                    MessageAction(label='🏭 Zone 3 (พิมพ์ 03...)', text='วิธีใช้ Zone 3'),
                    MessageAction(label='❓ วิธีค้นหา', text='วิธีใช้')
                ]
            )
        )
        line_bot_api.reply_message(event.reply_token, buttons)
        return

    if user_msg == "วิธีใช้" or user_msg == "วิธีใช้ Zone 2" or user_msg == "วิธีใช้ Zone 3":
        help_txt = (
            "🔍 **วิธีค้นหา Alarm**\n"
            "พิมพ์รหัสโซน 2 หลัก ตามด้วยรหัส Alarm 4 หลัก\n\n"
            "✅ **ตัวอย่าง Zone 2** (ขึ้นต้น 02)\n"
            "พิมพ์: `021001` หรือ `020001`\n\n"
            "✅ **ตัวอย่าง Zone 3** (ขึ้นต้น 03)\n"
            "พิมพ์: `031027` หรือ `030025`\n\n"
            "👇 ลองพิมพ์รหัสมาได้เลยครับ!"
        )
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=help_txt))
        return

    # --- เช็ค Session (เลือกเครื่อง) ---
    if user_id in user_sessions:
        session = user_sessions[user_id]
        send_alarm_details(event.reply_token, session['sheet_name'], session['alarm_id'], machine_filter=user_msg)
        del user_sessions[user_id]
        return

    # --- ระบบค้นหา (Spy Mode Logic) ---
    clean_msg = user_msg.replace(" ", "")
    
    if len(clean_msg) > 2 and clean_msg[:2] in ZONE_CONFIG:
        prefix = clean_msg[:2]
        raw_id = clean_msg[2:]
        sheet_name = ZONE_CONFIG[prefix]
        search_id = clean_id_format(raw_id)
        
        print(f"🔎 ค้นหา: '{search_id}' ในชีท '{sheet_name}'")

        if sheet_name not in sheets_data:
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text=f"❌ ไม่พบข้อมูล Sheet: {sheet_name}"))
            return

        df = sheets_data[sheet_name]
        matches = df[df['Alarm_ID'] == search_id]
        
        if matches.empty:
            print(f"❌ ผลลัพธ์: หาไม่เจอ")
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text=f"❌ ไม่พบรหัส {search_id} ในระบบครับ\n(ลองพิมพ์ 'เมนู' เพื่อดูวิธีใช้)"))
        else:
            print(f"✅ ผลลัพธ์: เจอ {len(matches)} รายการ")
            unique_machines = matches['Machine'].dropna().unique().tolist()
            
            if len(unique_machines) == 1:
                send_alarm_details(event.reply_token, sheet_name, search_id)
            else:
                user_sessions[user_id] = {'alarm_id': search_id, 'sheet_name': sheet_name}
                items = [QuickReplyButton(action=MessageAction(label="👀 ดูทั้งหมด", text="ดูทั้งหมด"))]
                for m in unique_machines:
                    label = (m[:17] + '..') if len(m) > 20 else m
                    items.append(QuickReplyButton(action=MessageAction(label=f"🔧 {label}", text=m)))
                
                line_bot_api.reply_message(
                    event.reply_token,
                    TextSendMessage(text=f"🔎 พบ {len(unique_machines)} เครื่อง\nกรุณาเลือกเครื่อง:", quick_reply=QuickReply(items=items))
                )
    else:
        # ถ้าพิมพ์ผิดๆ ถูกๆ ให้แนะนำกดเมนู (ยกเว้นคำทักทายที่ดักไว้แล้ว)
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text="❓ ไม่เข้าใจคำสั่ง\nพิมพ์ **'เมนู'** เพื่อเริ่มใช้งาน หรือพิมพ์รหัสเช่น **021001**"))

if __name__ == "__main__":
    print("🤖 บอทอัปเกรด (เพิ่มคำทักทาย) พร้อมทำงานแล้ว!")
    app.run(port=5000)