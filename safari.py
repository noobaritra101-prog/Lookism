import asyncio
import sqlite3
import json
import logging
import os
import re
import io
import zipfile
import time
from datetime import datetime, timedelta, timezone
from random import uniform
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError, 
    MessageNotModifiedError, 
    FloodWaitError,
    PhoneNumberInvalidError,
    PhoneCodeInvalidError
)
from aiohttp import web

# --- CONFIGURATION ---
API_ID = 26759620
API_HASH = 'e5c2cfff7011b7fee949ed8293bafde8'
BOT_TOKEN = '8099194577:AAEbWefIon2GS0f6xLSFietyaJuE3nxyw2g'
OWNER_ID = 5716292610
HEXA_ID = "HeXamonbot"
DEFAULT_LIST = ["Mewtwo","Lugia","Ho-Oh","Celebi","Latias","Latios",
  "Kyogre","Groudon","Rayquaza","Jirachi","Deoxys","Dialga","Palkia",
  "Regigigas","Giratina","Cresselia",
  "Darkrai","Shaymin","Arceus",
  "Victini","Reshiram","Zekrom","Kyurem",
  "Keldeo","Genesect",
  "Xerneas","Yveltal","Zygarde","Hoopa","Cosmog","Cosmoem","Solgaleo",
  "Lunala","Necrozma","Magearna","Marshadow","Zeraora","Meltan","Melmetal",
  "Zacian","Zamazenta","Eternatus","Kubfu","Urshifu","Glastrier","Spectrier","Calyrex",
  "Enamorus",]
LOG_FILE = "safari_bot.log"
IST = timezone(timedelta(hours=5, minutes=30))

# --- LOGGING SETUP ---
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# --- GLOBAL VARS ---
user_clients = {}
user_configs = {}
user_tasks = {}
temp_clients = {} # Used for the web login process
scheduler_settings = {
    'active': False,
    'start_time': "10:00 AM",
    'last_reset': None
}

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('hexabot.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (user_id INTEGER PRIMARY KEY, session TEXT, poke_list TEXT, ball TEXT,
                       total_matched INTEGER DEFAULT 0, total_caught INTEGER DEFAULT 0,
                       total_fled INTEGER DEFAULT 0, total_shiny INTEGER DEFAULT 0,
                       start_time TEXT, notification_status INTEGER DEFAULT 0, group_id INTEGER DEFAULT 0)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
    conn.commit()
    return conn

db = init_db()

# --- DATABASE HELPERS ---
def update_stat(user_id, column):
    cursor = db.cursor()
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    db.commit()
    if user_id in user_configs: user_configs[user_id]['stats'][column] += 1

def reset_daily_stats():
    cursor = db.cursor()
    cursor.execute("UPDATE users SET total_matched=0, total_caught=0, total_fled=0, total_shiny=0")
    db.commit()
    for uid in user_configs:
        user_configs[uid]['stats'] = {'total_caught': 0, 'total_fled': 0, 'total_matched': 0, 'total_shiny': 0}
    logger.info("[MAINTENANCE] Daily stats reset complete.")

def update_db_list(user_id, new_list):
    cursor = db.cursor()
    cursor.execute("UPDATE users SET poke_list = ? WHERE user_id = ?", (json.dumps(new_list), user_id))
    db.commit()

def update_notification_settings(user_id, status=None, group_id=None):
    cursor = db.cursor()
    if status is not None:
        cursor.execute("UPDATE users SET notification_status = ? WHERE user_id = ?", (status, user_id))
        if user_id in user_configs: user_configs[user_id]['notification_status'] = status
    if group_id is not None:
        cursor.execute("UPDATE users SET group_id = ? WHERE user_id = ?", (group_id, user_id))
        if user_id in user_configs: user_configs[user_id]['group_id'] = group_id
    db.commit()

def get_setting(key, default_value):
    cursor = db.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    result = cursor.fetchone()
    return result[0] if result else default_value

def set_setting(key, value):
    cursor = db.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    db.commit()

# --- MASTER BOT INSTANCE ---
master_bot = TelegramClient('master_bot', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# --- HELPER FUNCTIONS ---
async def send_notification(user_id, message, file_path=None):
    config = user_configs.get(user_id)
    if not config: return

    try:
        user = await master_bot.get_entity(user_id)
        first_name = user.first_name if user.first_name else "Hunter"
        header = f"**Notification for** [{first_name}](tg://user?id={user_id})"
    except:
        header = f"**Notification for** [User {user_id}](tg://user?id={user_id})"

    final_msg = f"{header}\n\n{message}"

    try:
        if file_path: await master_bot.send_file(user_id, file_path, caption=final_msg)
        else: await master_bot.send_message(user_id, final_msg)
    except: pass

    if config.get('notification_status') == 1:
        group_id = config.get('group_id')
        if group_id and group_id != 0 and group_id != user_id:
            try:
                if file_path: await master_bot.send_file(group_id, file_path, caption=final_msg)
                else: await master_bot.send_message(group_id, final_msg)
            except: pass

# --- ROBUST CLICKER ---
async def robust_click(client, chat_id, msg_id, text_to_click):
    attempt = 1
    max_retries = 4
    while attempt <= max_retries:
        try:
            msg = await client.get_messages(chat_id, ids=msg_id)
            if not msg or not msg.reply_markup:
                await asyncio.sleep(0.5)
                attempt += 1
                continue

            all_buttons = [b for row in msg.reply_markup.rows for b in row.buttons]
            target_index = -1
            
            for i, btn in enumerate(all_buttons):
                if text_to_click.lower() in btn.text.lower():
                    target_index = i
                    break
            
            if target_index == -1:
                await asyncio.sleep(0.5)
                attempt += 1
                continue

            await msg.click(target_index)
            logger.info(f"[CLICK] '{text_to_click}' on msg {msg_id}")
            await asyncio.sleep(uniform(0.6, 1.2)) 
            return True

        except FloodWaitError as e:
            logger.warning(f"[CLICK FLOOD] Sleeping {e.seconds}s")
            await asyncio.sleep(e.seconds + 1.0)
            attempt += 1
        except Exception as e:
            await asyncio.sleep(0.5)
            attempt += 1
    return False

# --- AUTO ENTER LOOP ---
async def auto_enter_loop(client, uid):
    for i in range(10):
        config = user_configs.get(uid)
        if not config or not config.get('hunting'): return 
        if config.get('mode') != 'SAFARI_INIT': return

        logger.info(f"[INIT] Sending /enter (Attempt {i+1}) for {uid}")
        try: await client.send_message(HEXA_ID, "/enter")
        except: pass
        await asyncio.sleep(5)

# --- HUNT LOOP ---
async def send_hunt_loop(client, chat_id, user_id):
    try:
        if isinstance(chat_id, str): target_id = (await client.get_entity(chat_id)).id
        else: target_id = chat_id
    except: return

    await asyncio.sleep(1)

    while True:
        if user_id not in user_configs: return
        config = user_configs[user_id]
        if not config.get('hunting'): return 
            
        if config.get('mode') == 'ENGAGED':
            engaged_since = config.get('engage_time', 0)
            if time.time() - engaged_since > 25:
                config['mode'] = 'SEARCHING'
            else:
                await asyncio.sleep(2.0)
                continue

        try:
            msgs = await client.get_messages(chat_id, limit=1)
            if msgs:
                if msgs[0].sender_id == target_id and "wait" in msgs[0].raw_text.lower():
                    await asyncio.sleep(uniform(2.5, 3.5))
                    continue
            
            await client.send_message(chat_id, "/hunt")
            
            for _ in range(20): 
                await asyncio.sleep(0.1)
                config = user_configs.get(user_id)
                if not config or not config.get('hunting'): return
                if config.get('mode') == 'ENGAGED': break 
            
            await asyncio.sleep(uniform(2.5, 4.0)) 

        except FloodWaitError as e:
            await asyncio.sleep(e.seconds + 2.0)
        except:
            await asyncio.sleep(2.0)

# --- USERBOT LOGIC ---
async def run_userbot(user_id, session_str):
    try:
        client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
        await client.connect()
        user_clients[user_id] = client
        logger.info(f"[CLIENT] User {user_id} connected.")
    except Exception as e:
        logger.error(f"FATAL: Could not connect user {user_id}: {e}")
        return

    async def process_safari_message(event):
        config = user_configs.get(user_id)
        if not config: return
        
        text = event.raw_text
        text_lower = text.lower()
        msg_id = event.message.id
        
        if not config.get('hunting'):
            if "already in the" in text_lower and "safari zone" in text_lower: pass 
            else: return 

        if "already played the safari game today" in text_lower:
            config['hunting'] = False; config['mode'] = 'STOPPED'
            return await send_notification(user_id, "[!] **Daily Limit Reached!**")

        if "daily hunt limit reached" in text_lower:
            config['hunting'] = False; config['mode'] = 'STOPPED'
            return await send_notification(user_id, "[!] **Daily Hunt Limit Reached!**")

        if "run out of safari balls" in text_lower:
            config['hunting'] = False; config['mode'] = 'STOPPED'
            return await send_notification(user_id, "[!] **Out of Safari Balls!**")

        if "safari game has finished" in text_lower:
            config['hunting'] = False; config['mode'] = 'STOPPED'
            return await send_notification(user_id, "[!] **Safari Session Finished!**")
        
        if "already in the" in text_lower and "safari zone" in text_lower:
            if config.get('mode') == 'SAFARI_INIT' or not config.get('hunting'):
                config['hunting'] = True; config['mode'] = 'SEARCHING'
                await send_notification(user_id, "[+] **Resumed Safari Session!**")
                asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return

        if not config.get('hunting') and config.get('mode') != 'ENGAGED': return

        if "✨ shiny found" in text_lower:
             update_stat(user_id, 'total_shiny')
             await send_notification(user_id, "★ **SHINY DETECTED!**\nAuto-catching process continues...")

        if "caught a wild" in text_lower:
            match = re.search(r"caught\s+a\s+wild\s+(.+?)[\.!]", text, re.IGNORECASE | re.DOTALL)
            poke_name = match.group(1).replace('\n', '').strip() if match else "Pokemon"
            update_stat(user_id, 'total_caught')
            
            success_msg = f"**{poke_name} Caught successfully**"
            try:
                if event.message.media:
                    path = await client.download_media(event.message)
                    await send_notification(user_id, success_msg, path)
                    os.remove(path)
                else: await send_notification(user_id, success_msg)
            except: await send_notification(user_id, success_msg)
            config['mode'] = 'SEARCHING'
            return 

        if "wild" in text_lower and "fled" in text_lower:
            update_stat(user_id, 'total_fled')
            config['mode'] = 'SEARCHING'
            return

        is_battle_screen = False
        if text.strip().startswith("Wild"): is_battle_screen = True
        elif event.message.reply_markup: 
            for row in event.message.reply_markup.rows:
                for btn in row.buttons:
                    if "throw ball" in btn.text.lower():
                        is_battle_screen = True; break

        if is_battle_screen:
            if "failed" in text_lower: await asyncio.sleep(uniform(1.5, 2.5)) 
            else: await asyncio.sleep(uniform(2.5, 4.0)) 
            config['mode'] = 'ENGAGED'; config['engage_time'] = time.time()
            await robust_click(client, HEXA_ID, msg_id, "Throw Ball")
            return

        if "appeared!" in text:
            if "limit:" in text_lower:
                 match = re.search(r"limit:\s*(\d+)/(\d+)", text_lower)
                 if match:
                    curr, limit = int(match.group(1)), int(match.group(2))
                    if curr >= limit and config['hunting']: 
                        config['hunting'] = False
                        await send_notification(user_id, f"[!] **Limit Reached ({curr}/{limit})**")

            match = re.search(r"wild\s+(.+?)\s+\(Lv", text, re.IGNORECASE)
            if match:
                pokemon_name = match.group(1).strip()
                is_shiny = "✨" in pokemon_name or "✨" in text
                target_found = False
                
                if is_shiny:
                    target_found = True; update_stat(user_id, 'total_shiny')
                    await send_notification(user_id, f"★ **SHINY DETECTED: {pokemon_name}**\nAuto-Catching...")
                else:
                    for p in config['list']:
                        if p.lower() in pokemon_name.lower():
                            target_found = True; break
                
                if target_found:
                    update_stat(user_id, 'total_matched')
                    config['mode'] = 'ENGAGED'; config['engage_time'] = time.time()
                    await asyncio.sleep(uniform(1.0, 2.0))
                    await robust_click(client, HEXA_ID, msg_id, "Engage")
            return

    @client.on(events.NewMessage(chats=HEXA_ID))
    async def msg_handler(event):
        if re.search(r"welcome to the .*? safari zone", event.raw_text.lower()):
            user_configs[user_id]['hunting'] = True; user_configs[user_id]['mode'] = 'SEARCHING'
            asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return
        await process_safari_message(event)

    @client.on(events.MessageEdited(chats=HEXA_ID))
    async def edit_handler(event):
        await process_safari_message(event)

    try: await client.run_until_disconnected()
    except asyncio.CancelledError: pass
    finally: await client.disconnect()

# ================= ALL-IN-ONE WEB API BRIDGE =================

# 1. CORS Middleware (Allows Netlify to talk to this Python script)
@web.middleware
async def cors_middleware(request, handler):
    if request.method == 'OPTIONS':
        return web.Response(headers={
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'POST, GET, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type',
        })
    try:
        response = await handler(request)
        response.headers['Access-Control-Allow-Origin'] = '*'
        return response
    except web.HTTPException as exc:
        exc.headers['Access-Control-Allow-Origin'] = '*'
        raise

# 2. Complete Login Helper
async def finalize_login(user_id, session_str):
    cursor = db.cursor()
    now = datetime.now().isoformat()
    cursor.execute("INSERT OR REPLACE INTO users (user_id, session, poke_list, ball, start_time) VALUES (?, ?, ?, ?, ?)", 
                   (user_id, session_str, json.dumps(DEFAULT_LIST), "Safari Ball", now))
    db.commit()
    
    user_configs[user_id] = {
        'list': DEFAULT_LIST, 'ball': "Safari Ball", 'hunting': False, 'mode': 'STOPPED',
        'stats': {'total_caught': 0, 'total_fled': 0, 'total_matched':0, 'total_shiny': 0}, 
        'notification_status': 0, 'group_id': 0
    }
    
    task = asyncio.create_task(run_userbot(user_id, session_str))
    user_tasks[user_id] = task
    logger.info(f"[WEB LOGIN] User {user_id} successfully logged in via Web.")
    
    try: await master_bot.send_message(user_id, "[+] **Website Login Successful!**\nYou are connected and ready to use /safari.")
    except: pass

# 3. API Endpoints
async def api_start(request):
    data = await request.json()
    phone = data.get('phone', '').strip()
    
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()
    
    try:
        await client.send_code_request(phone)
        temp_clients[phone] = client # Store client temporarily
        return web.json_response({"success": True, "message": "OTP sent"})
    except PhoneNumberInvalidError:
        return web.json_response({"success": False, "message": "Invalid phone number."})
    except Exception as e:
        return web.json_response({"success": False, "message": str(e)})

async def api_verify_otp(request):
    data = await request.json()
    phone = data.get('phone', '').strip()
    code = data.get('code', '').strip()
    uid = int(data.get('uid'))
    
    if phone not in temp_clients:
        return web.json_response({"success": False, "message": "Session expired."})
        
    client = temp_clients[phone]
    
    try:
        await client.sign_in(phone, code)
        session_string = client.session.save()
        await client.disconnect()
        del temp_clients[phone]
        
        # We start the bot directly from here!
        await finalize_login(uid, session_string)
        return web.json_response({"success": True})
        
    except SessionPasswordNeededError:
        return web.json_response({"success": True, "step": "password"})
    except PhoneCodeInvalidError:
        return web.json_response({"success": False, "message": "Invalid OTP code."})
    except Exception as e:
        return web.json_response({"success": False, "message": str(e)})

async def api_verify_password(request):
    data = await request.json()
    phone = data.get('phone', '').strip()
    password = data.get('password', '').strip()
    uid = int(data.get('uid'))
    
    if phone not in temp_clients:
        return web.json_response({"success": False, "message": "Session expired."})
        
    client = temp_clients[phone]
    
    try:
        await client.sign_in(password=password)
        session_string = client.session.save()
        await client.disconnect()
        del temp_clients[phone]
        
        # We start the bot directly from here!
        await finalize_login(uid, session_string)
        return web.json_response({"success": True})
        
    except Exception as e:
        return web.json_response({"success": False, "message": "Wrong password."})

# 4. Start the Server
async def start_web_server():
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_post('/api/start', api_start)
    app.router.add_post('/api/verify_otp', api_verify_otp)
    app.router.add_post('/api/verify_password', api_verify_password)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Stackhost normally assigns a PORT environment variable. If not, fallback to 8080.
    port = int(os.environ.get('PORT', 8080))
    site = web.TCPSite(runner, '0.0.0.0', port) 
    await site.start()
    logger.info(f"[SYSTEM] Internal Web API listening on port {port}")


# ================= COMMANDS & UI =================

@master_bot.on(events.NewMessage(pattern='/weblogin'))
async def cmd_weblogin(event):
    uid = event.sender_id
    if uid in user_configs: return await event.reply("(!) You are already logged in.")
    
    login_url = f"https://courageous-figolla-9d4f2b.netlify.app/?uid={uid}"
    await event.reply(
        "⎔ **Secure Web Login**\nClick the button below to authenticate. "
        "Once you enter your OTP on the site, you will automatically be logged in here.", 
        buttons=[[Button.url("🌐 Login via Website", login_url)]]
    )

@master_bot.on(events.NewMessage(pattern='/safari'))
async def cmd_safari(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Please /login first.")
    user_configs[uid]['hunting'] = True; user_configs[uid]['mode'] = 'SAFARI_INIT'
    await event.reply("■ **Safari Started!**\nInitiating sequence...")
    asyncio.create_task(auto_enter_loop(user_clients[uid], uid))

@master_bot.on(events.NewMessage(pattern='/exit'))
async def cmd_exit(event):
    uid = event.sender_id
    if uid in user_configs:
        user_configs[uid]['hunting'] = False; user_configs[uid]['mode'] = 'STOPPED'
        await event.reply("□ **Safari Stopped.**\nBot is now idle.")

@master_bot.on(events.NewMessage(pattern='/info'))
async def cmd_info(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Login first.")
    alert_text = "[Alerts: DM Only]" if user_configs[uid]['notification_status'] == 0 else "[Alerts: DM + Group]"
    await event.reply(get_status_text(uid), buttons=[
        [Button.inline(alert_text, b"toggle_alert_info")],
        [Button.inline("[Refresh Stats]", b"refresh_stats")]
    ])

def get_status_text(uid):
    stats = user_configs[uid]['stats']
    alert_text = "DM + Group [!]" if user_configs[uid]['notification_status'] == 1 else "DM Only [x]"
    return (f"⎔ **Hunter Info**\n━━━━━━━━━━━━━━━━━━\n"
            f"» **State:** {'[ON] Active' if user_configs[uid]['hunting'] else '[OFF] Idle'}\n"
            f"» **Alerts:** {alert_text}\n"
            f"» **Matched:** {stats['total_matched']} | **Caught:** {stats['total_caught']}\n"
            f"» **Fled:** {stats['total_fled']} | ★ **Shiny:** {stats['total_shiny']}\n━━━━━━━━━━━━━━━━━━")

@master_bot.on(events.CallbackQuery(data=b"refresh_stats"))
async def refresh_stats_handler(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            alert_text = "[Alerts: DM Only]" if user_configs[uid]['notification_status'] == 0 else "[Alerts: DM + Group]"
            await event.edit(get_status_text(uid), buttons=[
                [Button.inline(alert_text, b"toggle_alert_info")], [Button.inline("[Refresh Stats]", b"refresh_stats")]
            ])
        except MessageNotModifiedError: pass

@master_bot.on(events.NewMessage(pattern='/gc'))
async def cmd_gc(event):
    if event.is_private: return await event.reply("(!) Use inside Group.")
    uid = event.sender_id; gid = event.chat_id
    if uid in user_configs:
        update_notification_settings(uid, group_id=gid)
        await event.reply(f"[+] **Group Linked!**")

@master_bot.on(events.CallbackQuery(pattern=b"toggle_alert_(.*)"))
async def alert_toggle_handler(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.answer("Login required.", alert=True)
    new_status = 1 if user_configs[uid]['notification_status'] == 0 else 0
    update_notification_settings(uid, status=new_status)
    await event.answer(f"Alerts set to: {'DM + Group' if new_status == 1 else 'DM Only'}")
    try: await refresh_stats_handler(event)
    except: pass

@master_bot.on(events.NewMessage(pattern='/list'))
async def view_list(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("Login first.")
    formatted_list = "\n".join([f"• {p}" for p in user_configs[uid]['list']]) if user_configs[uid]['list'] else "Empty"
    await event.reply(f"≡ **Catch List:**\n{formatted_list}")

@master_bot.on(events.NewMessage(pattern='/push'))
async def add_list(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            items = [x.strip() for x in event.text.split('/push ', 1)[1].split(',') if x.strip()]
            added = []
            for item in items:
                if item.lower() not in [x.lower() for x in user_configs[uid]['list']]:
                    user_configs[uid]['list'].append(item); added.append(item)
            if added:
                update_db_list(uid, user_configs[uid]['list'])
                await event.reply(f"[+] Added: {', '.join(added)}")
        except: pass

@master_bot.on(events.NewMessage(pattern='/logout'))
async def cmd_logout(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) You are not logged in.")
    if uid in user_tasks: user_tasks[uid].cancel()
    if uid in user_clients:
        try: await user_clients[uid].disconnect()
        except: pass
    db.cursor().execute("DELETE FROM users WHERE user_id = ?", (uid,)); db.commit()
    if uid in user_configs: del user_configs[uid]
    await event.reply("[-] **Logged out.**")

@master_bot.on(events.NewMessage(pattern='/help'))
async def cmd_help(event):
    msg = ("⎔ **Safari Bot Interface**\n━━━━━━━━━━━━━━━━━━\n"
           "» /safari - Start\n» /exit - Stop\n» /info - Stats\n"
           "» /list - Catch List\n» /push <name> - Add to list\n"
           "» /weblogin - Login via Website\n» /logout - Logout\n» /gc - Set Group")
    await event.reply(msg)

# --- ROBUST SCHEDULER TASK ---
async def scheduler_loop():
    while True:
        now_ist = datetime.now(IST)
        time_str = now_ist.strftime("%I:%M %p") 
        if now_ist.hour == 5 and now_ist.minute == 0:
            today_str = now_ist.strftime("%Y-%m-%d")
            if scheduler_settings.get('last_reset') != today_str:
                reset_daily_stats()
                scheduler_settings['last_reset'] = today_str

        if scheduler_settings['active']:
            if time_str == scheduler_settings['start_time']:
                for uid, config in user_configs.items():
                    if not config['hunting']:
                        config['hunting'] = True; config['mode'] = 'SAFARI_INIT'
                        asyncio.create_task(auto_enter_loop(user_clients[uid], uid))
                await asyncio.sleep(65)
        await asyncio.sleep(10)

# --- MAIN ---
async def main():
    scheduler_settings['active'] = (get_setting('scheduler_active', 'False') == 'True')
    scheduler_settings['start_time'] = get_setting('scheduler_time', '10:00 AM')
    
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    for row in cursor.fetchall():
        data = dict(zip([d[0] for d in cursor.description], row))
        uid = data['user_id']
        try: current_list = json.loads(data['poke_list'])
        except: current_list = DEFAULT_LIST
        
        user_configs[uid] = {
            'list': current_list, 'ball': data['ball'], 'hunting': False, 'mode': 'STOPPED',
            'stats': {'total_caught': data['total_caught'], 'total_fled': data['total_fled'], 
                      'total_matched': data['total_matched'], 'total_shiny': data.get('total_shiny', 0)}, 
            'notification_status': data['notification_status'], 'group_id': data['group_id']
        }
        user_tasks[uid] = asyncio.create_task(run_userbot(uid, data['session']))
    
    asyncio.create_task(scheduler_loop())
    
    # Boot up the built-in web server!
    asyncio.create_task(start_web_server()) 
    
    logger.info("Bot started.")
    await master_bot.run_until_disconnected()

if __name__ == '__main__':
    master_bot.loop.run_until_complete(main())
