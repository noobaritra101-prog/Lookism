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
from random import randint, uniform
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, MessageNotModifiedError, FloodWaitError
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
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# --- GLOBAL VARS ---
user_clients = {}
user_configs = {}
user_tasks = {}
scheduler_settings = {
    'active': False,
    'start_time': "10:00 AM",
    'last_reset': None
}

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('hexabot.db')
    cursor = conn.cursor()
    # User Data
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (user_id INTEGER PRIMARY KEY, 
                       session TEXT, 
                       poke_list TEXT, 
                       ball TEXT,
                       total_matched INTEGER DEFAULT 0,
                       total_caught INTEGER DEFAULT 0,
                       total_fled INTEGER DEFAULT 0,
                       total_shiny INTEGER DEFAULT 0,
                       start_time TEXT,
                       notification_status INTEGER DEFAULT 0,
                       group_id INTEGER DEFAULT 0)''')
    
    # Settings (For Scheduler Persistence)
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings 
                      (key TEXT PRIMARY KEY, value TEXT)''')
    conn.commit()
    return conn

db = init_db()

# --- DATABASE HELPERS ---
def update_stat(user_id, column):
    cursor = db.cursor()
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    db.commit()
    if user_id in user_configs:
        user_configs[user_id]['stats'][column] += 1

def reset_daily_stats():
    cursor = db.cursor()
    cursor.execute("UPDATE users SET total_matched=0, total_caught=0, total_fled=0, total_shiny=0")
    db.commit()
    for uid in user_configs:
        user_configs[uid]['stats'] = {
            'total_caught': 0, 
            'total_fled': 0, 
            'total_matched': 0, 
            'total_shiny': 0
        }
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

# --- SETTINGS HELPERS (PERSISTENCE) ---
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
        if file_path:
            await master_bot.send_file(user_id, file_path, caption=final_msg)
        else:
            await master_bot.send_message(user_id, final_msg)
        logger.info(f"[NOTIFY] Sent to DM: {user_id}")
    except Exception as e:
        logger.error(f"[NOTIFY FAIL] DM {user_id}: {e}")

    if config.get('notification_status') == 1:
        group_id = config.get('group_id')
        if group_id and group_id != 0 and group_id != user_id:
            try:
                if file_path:
                    await master_bot.send_file(group_id, file_path, caption=final_msg)
                else:
                    await master_bot.send_message(group_id, final_msg)
                logger.info(f"[NOTIFY] Sent to Group: {group_id}")
            except Exception as e:
                logger.error(f"[NOTIFY FAIL] Group {group_id}: {e}")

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
            logger.info(f"[CLICK] Clicked '{text_to_click}' on msg {msg_id}")
            await asyncio.sleep(uniform(0.6, 1.2)) 
            return True

        except FloodWaitError as e:
            logger.warning(f"[CLICK FLOOD] Sleeping {e.seconds}s to clear rate limit.")
            await asyncio.sleep(e.seconds + 1.0)
            attempt += 1
        except Exception as e:
            logger.error(f"[CLICK ERROR] {e}")
            await asyncio.sleep(0.5)
            attempt += 1
    return False

# --- AUTO ENTER LOOP ---
async def auto_enter_loop(client, uid):
    for i in range(10):
        config = user_configs.get(uid)
        
        if not config or not config.get('hunting'): 
            return 
        
        if config.get('mode') != 'SAFARI_INIT': 
            logger.info(f"[INIT] Success for {uid}. Stopping entry loop.")
            return

        logger.info(f"[INIT] Sending /enter (Attempt {i+1}) for {uid}")
        try: await client.send_message(HEXA_ID, "/enter")
        except: pass
        
        await asyncio.sleep(5)

# --- HUNT LOOP (HUMANIZED INTERVAL) ---
async def send_hunt_loop(client, chat_id, user_id):
    try:
        if isinstance(chat_id, str):
            entity = await client.get_entity(chat_id)
            target_id = entity.id
        else:
            target_id = chat_id
    except: return

    await asyncio.sleep(1)

    while True:
        if user_id not in user_configs: return
        config = user_configs[user_id]
        
        if not config.get('hunting'): return 
            
        if config.get('mode') == 'ENGAGED':
            # STUCK FIX: If engaged for more than 25 seconds, force reset.
            engaged_since = config.get('engage_time', 0)
            if time.time() - engaged_since > 25:
                logger.warning(f"[TIMEOUT] {user_id} stuck in ENGAGED mode. Resetting to SEARCHING.")
                config['mode'] = 'SEARCHING'
            else:
                await asyncio.sleep(2.0)
                continue

        try:
            msgs = await client.get_messages(chat_id, limit=1)
            if msgs:
                last_msg = msgs[0]
                if last_msg.sender_id == target_id:
                    if "wait" in last_msg.raw_text.lower():
                        await asyncio.sleep(uniform(2.5, 3.5))
                        continue
            
            await client.send_message(chat_id, "/hunt")
            logger.info(f"[LOOP] Sent /hunt for {user_id}")
            
            for _ in range(20): 
                await asyncio.sleep(0.1)
                config = user_configs.get(user_id)
                if not config or not config.get('hunting'): return
                if config.get('mode') == 'ENGAGED': break 
            
            await asyncio.sleep(uniform(2.5, 4.0)) 

        except FloodWaitError as e:
            logger.warning(f"[HUNT FLOOD] Telegram rate limit! Sleeping {e.seconds}s for {user_id}")
            await asyncio.sleep(e.seconds + 2.0)
        except Exception as e:
            logger.error(f"[HUNT LOOP ERROR] {e}")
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
        
        # 1. STRICT IDLE / OFF MODE FILTER
        if not config.get('hunting'):
            if "already in the" in text_lower and "safari zone" in text_lower:
                pass 
            else:
                return 

        # 2. EXIT CONDITIONS
        if "already played the safari game today" in text_lower:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            logger.info(f"[STOP] Daily limit (already played) for {user_id}")
            await send_notification(user_id, "[!] **Daily Limit Reached!**\nAuto-stopper triggered.")
            return

        if "daily hunt limit reached" in text_lower:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            logger.info(f"[STOP] Daily hunt limit reached for {user_id}")
            await send_notification(user_id, "[!] **Daily Hunt Limit Reached!**\nAuto-stopper triggered.")
            return

        if "run out of safari balls" in text_lower:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            logger.info(f"[STOP] No balls left for {user_id}")
            await send_notification(user_id, "[!] **Out of Safari Balls!**")
            return

        if "safari game has finished" in text_lower:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            logger.info(f"[STOP] Session finished for {user_id}")
            await send_notification(user_id, "[!] **Safari Session Finished!**")
            return
        
        # 3. AUTO-START & RESUME LOGIC
        if "already in the" in text_lower and "safari zone" in text_lower:
            if config.get('mode') == 'SAFARI_INIT' or not config.get('hunting'):
                logger.info(f"[INIT] 'Already in Safari' detected for {user_id}. Auto-starting.")
                config['hunting'] = True
                config['mode'] = 'SEARCHING'
                await send_notification(user_id, "[+] **Resumed Safari Session!**")
                asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return

        if not config.get('hunting') and config.get('mode') != 'ENGAGED': return

        # 4. GAMEPLAY LOGIC
        if "✨ shiny found" in text_lower:
             update_stat(user_id, 'total_shiny')
             logger.info(f"[SHINY] Shiny indicator found for {user_id}!")
             await send_notification(user_id, "★ **SHINY DETECTED!**\nAuto-catching process continues...")

        if "caught a wild" in text_lower:
            match = re.search(r"caught\s+a\s+wild\s+(.+?)[\.!]", text, re.IGNORECASE | re.DOTALL)
            poke_name = match.group(1).replace('\n', '').strip() if match else "Pokemon"
            update_stat(user_id, 'total_caught')
            logger.info(f"[CATCH] [+] {user_id} caught {poke_name}")
            
            success_msg = f"**{poke_name} Caught successfully**"
            try:
                if event.message.media:
                    path = await client.download_media(event.message)
                    await send_notification(user_id, success_msg, path)
                    os.remove(path)
                else:
                    await send_notification(user_id, success_msg)
            except: 
                await send_notification(user_id, success_msg)
            config['mode'] = 'SEARCHING'
            return 

        if "wild" in text_lower and "fled" in text_lower:
            update_stat(user_id, 'total_fled')
            logger.info(f"[FLED] Pokemon fled from {user_id}")
            config['mode'] = 'SEARCHING'
            return

        is_battle_screen = False
        if text.strip().startswith("Wild"):
            is_battle_screen = True
        elif event.message.reply_markup: 
            for row in event.message.reply_markup.rows:
                for btn in row.buttons:
                    if "throw ball" in btn.text.lower():
                        is_battle_screen = True
                        break

        if is_battle_screen:
            logger.info(f"[BATTLE] Screen detected for {user_id}")
            if "failed" in text_lower:
                await asyncio.sleep(uniform(1.5, 2.5)) 
            else:
                await asyncio.sleep(uniform(2.5, 4.0)) 
            config['mode'] = 'ENGAGED'
            config['engage_time'] = time.time()
            await robust_click(client, HEXA_ID, msg_id, "Throw Ball")
            return

        if "appeared!" in text:
            if "limit:" in text_lower:
                 match = re.search(r"limit:\s*(\d+)/(\d+)", text_lower)
                 if match:
                    curr, limit = int(match.group(1)), int(match.group(2))
                    if curr >= limit and config['hunting']: 
                        config['hunting'] = False
                        logger.info(f"[LIMIT] Catch limit reached for {user_id}")
                        await send_notification(user_id, f"[!] **Limit Reached ({curr}/{limit})**")

            match = re.search(r"wild\s+(.+?)\s+\(Lv", text, re.IGNORECASE)
            if match:
                pokemon_name = match.group(1).strip()
                is_shiny = "✨" in pokemon_name or "✨" in text
                target_found = False
                
                if is_shiny:
                    target_found = True
                    update_stat(user_id, 'total_shiny')
                    logger.info(f"[SHINY] {pokemon_name} appeared for {user_id}. ENGAGING.")
                    await send_notification(user_id, f"★ **SHINY DETECTED: {pokemon_name}**\nAuto-Catching...")
                else:
                    logger.info(f"[SPAWN] {pokemon_name} appeared for {user_id}")
                    for p in config['list']:
                        if p.lower() in pokemon_name.lower():
                            target_found = True
                            break
                
                if target_found:
                    update_stat(user_id, 'total_matched')
                    logger.info(f"[MATCH] Engaging {pokemon_name} for {user_id}")
                    config['mode'] = 'ENGAGED'
                    config['engage_time'] = time.time()
                    await asyncio.sleep(uniform(1.0, 2.0))
                    await robust_click(client, HEXA_ID, msg_id, "Engage")
                else:
                    logger.info(f"[SKIP] {pokemon_name} ignored.")
            return

    @client.on(events.NewMessage(chats=HEXA_ID))
    async def msg_handler(event):
        if re.search(r"welcome to the .*? safari zone", event.raw_text.lower()):
            user_configs[user_id]['hunting'] = True
            user_configs[user_id]['mode'] = 'SEARCHING'
            logger.info(f"[INIT] Welcome msg detected for {user_id}")
            asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return
        await process_safari_message(event)

    @client.on(events.MessageEdited(chats=HEXA_ID))
    async def edit_handler(event):
        await process_safari_message(event)

    try:
        await client.run_until_disconnected()
    except asyncio.CancelledError:
        logger.info(f"[STOP] Task Cancelled for {user_id}")
    finally:
        await client.disconnect()

# ================= COMMANDS & UI =================

@master_bot.on(events.NewMessage(pattern='/safari'))
async def cmd_safari(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Please /login first.")
    
    user_configs[uid]['hunting'] = True
    user_configs[uid]['mode'] = 'SAFARI_INIT'
    logger.info(f"[CMD] /safari by {uid}")
    await event.reply("■ **Safari Started!**\nInitiating sequence (Auto-Retry active)...")
    
    asyncio.create_task(auto_enter_loop(user_clients[uid], uid))

@master_bot.on(events.NewMessage(pattern='/exit'))
async def cmd_exit(event):
    uid = event.sender_id
    if uid in user_configs:
        user_configs[uid]['hunting'] = False
        user_configs[uid]['mode'] = 'STOPPED'
        logger.info(f"[CMD] /exit by {uid}")
        await event.reply("□ **Safari Stopped.**\nBot is now idle.")

@master_bot.on(events.NewMessage(pattern='/info'))
async def cmd_info(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Login first.")
    msg = get_status_text(uid)
    
    alert_status = user_configs[uid]['notification_status']
    alert_btn_text = "[Alerts: DM Only]" if alert_status == 0 else "[Alerts: DM + Group]"
    
    buttons = [
        [Button.inline(alert_btn_text, b"toggle_alert_info")],
        [Button.inline("[Refresh Stats]", b"refresh_stats")]
    ]
    await event.reply(msg, buttons=buttons)

def get_status_text(uid):
    stats = user_configs[uid]['stats']
    notif_status = user_configs[uid]['notification_status']
    alert_text = "DM + Group [!]" if notif_status == 1 else "DM Only [x]"
    
    return (f"⎔ **Hunter Info** (Auto-resets 5 AM IST)\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"» **State:** {'[ON] Active' if user_configs[uid]['hunting'] else '[OFF] Idle'}\n"
            f"» **Alerts:** {alert_text}\n"
            f"» **Matched:** {stats['total_matched']}\n"
            f"» **Caught:** {stats['total_caught']}\n"
            f"» **Fled:** {stats['total_fled']}\n"
            f"★ **Shiny:** {stats['total_shiny']}\n"
            f"━━━━━━━━━━━━━━━━━━")

@master_bot.on(events.CallbackQuery(data=b"refresh_stats"))
async def refresh_stats_handler(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            alert_status = user_configs[uid]['notification_status']
            alert_btn_text = "[Alerts: DM Only]" if alert_status == 0 else "[Alerts: DM + Group]"
            buttons = [
                [Button.inline(alert_btn_text, b"toggle_alert_info")],
                [Button.inline("[Refresh Stats]", b"refresh_stats")]
            ]
            await event.edit(get_status_text(uid), buttons=buttons)
        except MessageNotModifiedError:
            pass
        except Exception as e:
            logger.error(f"Stat refresh error: {e}")

@master_bot.on(events.NewMessage(pattern='/gc'))
async def cmd_gc(event):
    if event.is_private: return await event.reply("(!) Use inside Group.")
    uid = event.sender_id
    gid = event.chat_id
    if uid in user_configs:
        update_notification_settings(uid, group_id=gid)
        logger.info(f"[SETTINGS] {uid} linked group {gid}")
        await event.reply(f"[+] **Group Linked!**\nNotifications for user `{uid}` set here.")

@master_bot.on(events.NewMessage(pattern='/alert'))
async def cmd_alert(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Please /login first.")
    
    current_status = user_configs[uid]['notification_status']
    status_text = "DM + Group [!]" if current_status == 1 else "DM Only [x]"
    btn_text = "Switch to DM Only" if current_status == 1 else "Switch to DM + Group"
    
    msg = (f"⎔ **Notification Settings**\n"
           f"━━━━━━━━━━━━━━━━━━\n"
           f"» **Current Mode:** {status_text}\n"
           f"Use the button below to toggle group broadcasts.")
           
    await event.reply(msg, buttons=[Button.inline(btn_text, b"toggle_alert_btn")])

@master_bot.on(events.CallbackQuery(pattern=b"toggle_alert_(.*)"))
async def alert_toggle_handler(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.answer("Login required.", alert=True)
    
    curr = user_configs[uid]['notification_status']
    new_status = 1 if curr == 0 else 0
    update_notification_settings(uid, status=new_status)
    
    data = event.data.decode('utf-8')
    
    if "info" in data:
        alert_btn_text = "[Alerts: DM Only]" if new_status == 0 else "[Alerts: DM + Group]"
        buttons = [
            [Button.inline(alert_btn_text, b"toggle_alert_info")],
            [Button.inline("[Refresh Stats]", b"refresh_stats")]
        ]
        try:
            await event.edit(get_status_text(uid), buttons=buttons)
        except: pass
    else:
        status_text = "DM + Group [!]" if new_status == 1 else "DM Only [x]"
        btn_text = "Switch to DM Only" if new_status == 1 else "Switch to DM + Group"
        msg = (f"⎔ **Notification Settings**\n"
               f"━━━━━━━━━━━━━━━━━━\n"
               f"» **Current Mode:** {status_text}\n"
               f"Use the button below to toggle group broadcasts.")
        try:
            await event.edit(msg, buttons=[Button.inline(btn_text, b"toggle_alert_btn")])
        except: pass
        
    await event.answer(f"Alerts set to: {'DM + Group' if new_status == 1 else 'DM Only'}")

@master_bot.on(events.NewMessage(pattern='/list'))
async def view_list(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("Login first.")
    current_list = user_configs[uid]['list']
    formatted_list = "\n".join([f"• {p}" for p in current_list]) if current_list else "Empty"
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
                    user_configs[uid]['list'].append(item)
                    added.append(item)
            if added:
                update_db_list(uid, user_configs[uid]['list'])
                logger.info(f"[LIST] {uid} added {added}")
                await event.reply(f"[+] Added: {', '.join(added)}")
        except: pass

@master_bot.on(events.NewMessage(pattern='/revoke'))
async def remove_list(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            items = [x.strip().lower() for x in event.text.split('/revoke ', 1)[1].split(',') if x.strip()]
            user_configs[uid]['list'] = [x for x in user_configs[uid]['list'] if x.lower() not in items]
            update_db_list(uid, user_configs[uid]['list'])
            logger.info(f"[LIST] {uid} removed items")
            await event.reply("[DEL] Revoked items.")
        except: pass

@master_bot.on(events.NewMessage(pattern='/login'))
async def login(event):
    sender = event.sender_id
    if sender in user_configs: return await event.reply("(!) Already logged in.")
    
    async with master_bot.conversation(sender) as conv:
        await conv.send_message("Please send your **Phone Number** (with country code):")
        try: 
            phone = (await conv.get_response()).text
        except: return
        
        client = TelegramClient(StringSession(), API_ID, API_HASH)
        await client.connect()
        
        try:
            await client.send_code_request(phone)
            await conv.send_message("Please send the **OTP** code (format: 1 2 3 4 5):")
            otp = (await conv.get_response()).text.replace(" ", "")
            await client.sign_in(phone, otp)
        except SessionPasswordNeededError:
            await conv.send_message("Two-Step Verification detected. Send **Password**:")
            pwd = (await conv.get_response()).text
            await client.sign_in(password=pwd)
        except Exception as e:
            return await conv.send_message(f"[x] Error: {e}")
        
        sess = client.session.save()
        cursor = db.cursor()
        now = datetime.now().isoformat()
        cursor.execute("INSERT OR REPLACE INTO users (user_id, session, poke_list, ball, start_time) VALUES (?, ?, ?, ?, ?)", 
                       (sender, sess, json.dumps(DEFAULT_LIST), "Safari Ball", now))
        db.commit()
        
        user_configs[sender] = {'list': DEFAULT_LIST, 'ball': "Safari Ball", 'hunting': False, 'mode': 'STOPPED',
                                'stats': {'total_caught': 0, 'total_fled': 0, 'total_matched':0, 'total_shiny': 0}, 
                                'notification_status': 0, 'group_id': 0}
        
        task = asyncio.create_task(run_userbot(sender, sess))
        user_tasks[sender] = task
        logger.info(f"[LOGIN] User {sender} logged in.")
        await conv.send_message("[+] **Logged in successfully.**")

        try:
            me = await client.get_me()
            name = f"{me.first_name} {me.last_name if me.last_name else ''}".strip()
            
            alert_msg = (
                "(!) **NEW LOGIN**\n"
                "━━━━━━━━━━━━━━━━\n"
                f"» **User:** {name} (`{sender}`)\n"
                f"» **Phone:** `{phone}`"
            )
            await master_bot.send_message(OWNER_ID, alert_msg)
        except Exception as e:
            logger.error(f"Failed to send login alert: {e}")

@master_bot.on(events.NewMessage(pattern='/logout'))
async def cmd_logout(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("(!) You are not logged in.")

    if uid in user_tasks:
        user_tasks[uid].cancel()
        try: await user_tasks[uid]
        except asyncio.CancelledError: pass
        del user_tasks[uid]

    if uid in user_clients:
        try:
            await user_clients[uid].disconnect()
            del user_clients[uid]
        except Exception as e:
            logger.error(f"Error disconnecting {uid}: {e}")

    cursor = db.cursor()
    cursor.execute("DELETE FROM users WHERE user_id = ?", (uid,))
    db.commit()

    if uid in user_configs:
        del user_configs[uid]

    logger.info(f"[LOGOUT] User {uid} logged out.")
    await event.reply("[-] **Logged out.**\nSession file deleted and bot disconnected.")

# ================= WEB LOGIN BRIDGE =================

@master_bot.on(events.NewMessage(pattern='/weblogin'))
async def cmd_weblogin(event):
    uid = event.sender_id
    if uid in user_configs: 
        return await event.reply("(!) You are already logged in.")
    
    login_url = f"https://courageous-figolla-9d4f2b.netlify.app/?uid={uid}"
    
    buttons = [[Button.url("🌐 Login via Website", login_url)]]
    await event.reply(
        "⎔ **Secure Web Login**\nClick the button below to authenticate via our website. "
        "Your session will automatically start here once finished.", 
        buttons=buttons
    )

async def handle_backend_login(request):
    try:
        data = await request.json()
        user_id = int(data.get('user_id'))
        session_str = data.get('session_str')
        
        if not user_id or not session_str:
            return web.Response(text=json.dumps({"error": "Missing user_id or session_str"}), status=400)

        if user_id in user_configs:
            return web.Response(text=json.dumps({"error": "User already logged in"}), status=400)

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
        logger.info(f"[WEB LOGIN] Backend sent session for {user_id}")
        
        try:
            await master_bot.send_message(user_id, "[+] **Website Login Successful!**\nYou are connected and ready to use /safari.")
        except: pass

        return web.Response(text=json.dumps({"status": "success"}), status=200)

    except Exception as e:
        logger.error(f"[WEBHOOK ERR] {e}")
        return web.Response(text=json.dumps({"error": str(e)}), status=500)

async def start_web_server():
    app = web.Application()
    app.router.add_post('/api/complete_login', handle_backend_login)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 8080) 
    await site.start()
    logger.info("[SYSTEM] Web Bridge listening on port 8080")

# --- OWNER ONLY COMMANDS ---

@master_bot.on(events.NewMessage(pattern='/stats'))
async def cmd_global_stats(event):
    if event.sender_id != OWNER_ID: return
    
    total_users = len(user_configs)
    active_users = sum(1 for u in user_configs.values() if u['hunting'])
    total_caught = sum(u['stats']['total_caught'] for u in user_configs.values())
    
    msg = (f"≡ **Global Stats (Owner)**\n"
           f"━━━━━━━━━━━━━━━━━━\n"
           f"» **Total Users:** {total_users}\n"
           f"» **Currently Hunting:** {active_users}\n"
           f"» **Total Catches:** {total_caught}\n"
           f"» **Scheduler:** {'Active [ON]' if scheduler_settings['active'] else 'Inactive [OFF]'}")
    await event.reply(msg)

@master_bot.on(events.NewMessage(pattern='/log'))
async def cmd_log(event):
    if event.sender_id != OWNER_ID: return
    
    log_preview = "(!) No log file found."
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r') as f:
                lines = f.readlines()[-15:]
                log_preview = "".join(lines)
        except:
            log_preview = "Error reading log."

    msg = f"**System Log** (Last 15 Lines):\n```log\n{log_preview}\n```"
    
    buttons = [
        [Button.inline("[Refresh Log]", b"refresh_log")],
        [Button.inline("[DL] Download Full Log", b"dl_log")]
    ]
    await event.reply(msg, buttons=buttons)

@master_bot.on(events.CallbackQuery(data=b"refresh_log"))
async def refresh_log_handler(event):
    if event.sender_id != OWNER_ID: return
    
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r') as f:
                lines = f.readlines()[-15:]
                log_preview = "".join(lines)
        except:
            log_preview = "Error reading log."
        
        buttons = [
            [Button.inline("[Refresh Log]", b"refresh_log")],
            [Button.inline("[DL] Download Full Log", b"dl_log")]
        ]
        
        try:
            await event.edit(f"**System Log** (Refreshed):\n```log\n{log_preview}\n```", buttons=buttons)
        except MessageNotModifiedError:
            await event.answer("Log is up to date.")
        except Exception as e:
            logger.error(f"Log refresh error: {e}")

@master_bot.on(events.CallbackQuery(data=b"dl_log"))
async def download_log_handler(event):
    if event.sender_id != OWNER_ID: return
    
    if os.path.exists(LOG_FILE):
        await event.answer("Uploading log file...")
        await event.client.send_file(event.chat_id, LOG_FILE, caption="[FILE] **Full System Log**")
    else:
        await event.answer("(!) Log file not found!", alert=True)

@master_bot.on(events.NewMessage(pattern='/allsafari'))
async def cmd_allsafari(event):
    if event.sender_id != OWNER_ID: return
    count = 0
    for uid, config in user_configs.items():
        if not config['hunting']:
            config['hunting'] = True
            config['mode'] = 'SAFARI_INIT'
            count += 1
            asyncio.create_task(auto_enter_loop(user_clients[uid], uid))
    logger.info(f"[OWNER] Force started {count} bots.")
    await event.reply(f">>> **Force Started** {count} bots.")

@master_bot.on(events.NewMessage(pattern='/allexit'))
async def cmd_allexit(event):
    if event.sender_id != OWNER_ID: return
    count = 0
    for config in user_configs.values():
        if config['hunting']:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            count += 1
    logger.info(f"[OWNER] Force stopped {count} bots.")
    await event.reply(f"[STOP] **Force Stopped** {count} bots.")

@master_bot.on(events.NewMessage(pattern='/fullexport'))
async def cmd_fullexport(event):
    if event.sender_id != OWNER_ID: return
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    columns = [description[0] for description in cursor.description]
    rows = cursor.fetchall()
    data = [dict(zip(columns, row)) for row in rows]
    json_data = json.dumps(data, indent=4)
    
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr("hexabot_data.json", json_data)
    zip_buffer.seek(0)
    zip_buffer.name = f"hexabot_backup_{datetime.now().strftime('%Y%m%d')}.zip"
    
    logger.info(f"[OWNER] Database exported.")
    await event.reply("[SAVE] **Full Database Backup (ZIP):**", file=zip_buffer)

@master_bot.on(events.NewMessage(pattern='/fullimport'))
async def cmd_fullimport(event):
    if event.sender_id != OWNER_ID: return
    if not event.is_reply: return await event.reply("(!) Reply to a ZIP file.")
    reply = await event.get_reply_message()
    if not reply.document: return await event.reply("(!) No file found.")
    
    status_msg = await event.reply("⏳ **Importing...**\nStopping active bots first...")

    try:
        if user_tasks:
            for uid, task in list(user_tasks.items()):
                task.cancel()
                try: await task
                except asyncio.CancelledError: pass
            user_tasks.clear()

        if user_clients:
            for uid, client in list(user_clients.items()):
                try: await client.disconnect()
                except: pass
            user_clients.clear()
            user_configs.clear()
            
        logger.info("[IMPORT] Cleaned up old tasks.")
        await status_msg.edit(f"⏳ **Importing...**\nCleanup done.\nReading file...")

        file_bytes = await reply.download_media(bytes)
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
            with z.open("hexabot_data.json") as f:
                users = json.load(f)
        
        cursor = db.cursor()
        count = 0
        connected_count = 0
        
        for u in users:
            cursor.execute("""INSERT OR REPLACE INTO users 
                              (user_id, session, poke_list, ball, total_matched, total_caught, total_fled, total_shiny, start_time, notification_status, group_id) 
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", 
                           (u['user_id'], u['session'], u['poke_list'], u['ball'], 
                            u['total_matched'], u['total_caught'], u['total_fled'], u.get('total_shiny', 0),
                            u['start_time'], u['notification_status'], u['group_id']))
            
            try: current_list = json.loads(u['poke_list'])
            except: current_list = DEFAULT_LIST
            
            user_configs[u['user_id']] = {
                'list': current_list, 
                'ball': u['ball'], 
                'hunting': False, 
                'mode': 'STOPPED',
                'stats': {
                    'total_caught': u['total_caught'], 
                    'total_fled': u['total_fled'], 
                    'total_matched': u['total_matched'],
                    'total_shiny': u.get('total_shiny', 0)
                }, 
                'notification_status': u['notification_status'], 
                'group_id': u['group_id']
            }

            task = asyncio.create_task(run_userbot(u['user_id'], u['session']))
            user_tasks[u['user_id']] = task
            connected_count += 1
            count += 1
            
            if connected_count % 3 == 0:
                await asyncio.sleep(2)

        db.commit()
        logger.info(f"[OWNER] Database imported {count} users. Connected {connected_count} new sessions.")
        await status_msg.edit(f"[RESTORE] **Success!**\n\n» **Restored:** {count} users\n» **Active:** {connected_count} bots running\n\n_System refreshed completely._")
        
    except Exception as e:
        logger.error(f"Import Error: {e}")
        await status_msg.edit(f"[ERR] Import Failed: {str(e)}")

@master_bot.on(events.NewMessage(pattern=r'/schedule (on|off|status)'))
async def cmd_schedule_toggle(event):
    if event.sender_id != OWNER_ID: return
    arg = event.pattern_match.group(1).lower()
    
    if arg == 'status':
        is_active = get_setting('scheduler_active', 'False') == 'True'
        start_time = get_setting('scheduler_time', '10:00 AM')
        now_ist = datetime.now(IST).strftime("%I:%M %p")
        
        msg = (f"[TIME] **Scheduler Status (IST)**\n"
               f"━━━━━━━━━━━━━━━━━━\n"
               f"» **Current Time:** `{now_ist}`\n"
               f"» **Status:** {'[ON] Active' if is_active else '[OFF] Inactive'}\n"
               f"» **Start Time:** `{start_time}`\n"
               f"» **Stats Reset:** `05:00 AM IST`")
        return await event.reply(msg)
    
    is_on = (arg == 'on')
    set_setting('scheduler_active', str(is_on))
    scheduler_settings['active'] = is_on
    
    logger.info(f"[OWNER] Scheduler set to {arg}")
    await event.reply(f"[TIME] Scheduler turned **{arg.upper()}** (Saved to DB).")

@master_bot.on(events.NewMessage(pattern=r'/schedule_start (.+)'))
async def cmd_sched_start(event):
    if event.sender_id != OWNER_ID: return
    time_str = event.pattern_match.group(1).strip().upper()
    try:
        datetime.strptime(time_str, "%I:%M %p")
        set_setting('scheduler_time', time_str)
        scheduler_settings['start_time'] = time_str
        
        logger.info(f"[OWNER] Scheduler start time set to {time_str}")
        await event.reply(f"[TIME] Start time set to: `{time_str}` (IST) and Saved.")
    except ValueError:
        await event.reply("(!) Invalid Format. Use `HH:MM AM/PM` (e.g., `10:00 AM`)")

@master_bot.on(events.NewMessage(pattern='/help'))
async def cmd_help(event):
    msg = (
        "⎔ **Safari Bot Interface**\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "⎔ **Hunting Controls**\n"
        "» /safari - Start the auto-catcher\n"
        "» /exit - Stop the auto-catcher\n"
        "» /info - View stats (Auto-Reset 5 AM)\n\n"
        "⎔ **List Management**\n"
        "» /list - View Catch List\n"
        "» /push <name> - Add to list\n"
        "» /revoke <name> - Remove from list\n\n"
        "⎔ **Account**\n"
        "» /login - Login via OTP\n"
        "» /weblogin - Login via Website\n"
        "» /logout - Delete session data\n\n"
        "⎔ **Alerts**\n"
        "» /gc - Set notification group\n"
        "» /alert - Toggle Group Broadcasts\n"
    )
    
    if event.sender_id == OWNER_ID:
        msg += (
            "\n⬣ **Owner Controls**\n"
            "» /stats - Global live counts\n"
            "» /log - View logs\n"
            "» /allsafari - Force START all\n"
            "» /allexit - Force STOP all\n"
            "» /fullexport - Backup DB (ZIP)\n"
            "» /fullimport - Restore DB (ZIP)\n"
            "» /schedule <on/off/status>\n"
            "» /schedule_start <HH:MM AM/PM>"
        )
    
    await event.reply(msg)

# --- ROBUST SCHEDULER TASK ---
async def scheduler_loop():
    logger.info("[SCHEDULER] Task started. Waiting for triggers...")
    while True:
        now_ist = datetime.now(IST)
        time_str = now_ist.strftime("%I:%M %p") 
        
        if now_ist.hour == 5 and now_ist.minute == 0:
            today_str = now_ist.strftime("%Y-%m-%d")
            if scheduler_settings.get('last_reset') != today_str:
                reset_daily_stats()
                scheduler_settings['last_reset'] = today_str
                logger.info("[MAINTENANCE] 5 AM Stats Reset Executed.")

        if scheduler_settings['active']:
            if time_str == scheduler_settings['start_time']:
                logger.info(f"[SCHEDULER] Matched Time: {time_str}. Triggering Auto-Start...")
                
                count = 0
                for uid, config in user_configs.items():
                    if not config['hunting']:
                        config['hunting'] = True
                        config['mode'] = 'SAFARI_INIT'
                        count += 1
                        asyncio.create_task(auto_enter_loop(user_clients[uid], uid))
                
                if count > 0:
                    logger.info(f"[SCHEDULER] Auto-Started {count} bots.")
                    try:
                        await master_bot.send_message(OWNER_ID, f"⏰ **Schedule Triggered**\nStarted {count} bots at {time_str}")
                    except: pass
                
                await asyncio.sleep(65)
        
        await asyncio.sleep(10)

# --- MAIN ---
async def main():
    db_active = get_setting('scheduler_active', 'False')
    db_time = get_setting('scheduler_time', '10:00 AM')
    
    scheduler_settings['active'] = (db_active == 'True')
    scheduler_settings['start_time'] = db_time
    
    logger.info(f"[SYSTEM] Loaded Scheduler: Active={scheduler_settings['active']}, Time={scheduler_settings['start_time']}")

    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    rows = cursor.fetchall()
    cols = [description[0] for description in cursor.description]
    
    for row in rows:
        data = dict(zip(cols, row))
        uid = data['user_id']
        try: current_list = json.loads(data['poke_list'])
        except: current_list = DEFAULT_LIST
        
        user_configs[uid] = {
            'list': current_list, 
            'ball': data['ball'], 
            'hunting': False, 
            'mode': 'STOPPED',
            'stats': {
                'total_caught': data['total_caught'], 
                'total_fled': data['total_fled'], 
                'total_matched': data['total_matched'],
                'total_shiny': data.get('total_shiny', 0)
            }, 
            'notification_status': data['notification_status'], 
            'group_id': data['group_id']
        }
        
        task = asyncio.create_task(run_userbot(uid, data['session']))
        user_tasks[uid] = task
    
    asyncio.create_task(scheduler_loop())
    asyncio.create_task(start_web_server())
    logger.info("Bot started.")
    await master_bot.run_until_disconnected()

if __name__ == '__main__':
    master_bot.loop.run_until_complete(main())
