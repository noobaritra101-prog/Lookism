import asyncio
import sqlite3
import json
import logging
import os
import re
import io
import zipfile
from datetime import datetime, timedelta, timezone
from random import randint, uniform
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError, MessageNotModifiedError, FloodWaitError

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

# Suppress Telethon "Sleeping for Xs" logs
logging.getLogger('telethon').setLevel(logging.WARNING)

# --- GLOBAL VARS ---
user_clients = {}
user_configs = {}
scheduler_settings = {
    'active': False,
    'start_time': "08:00 AM",
    'last_reset': None
}

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('hexabot.db')
    cursor = conn.cursor()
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

# --- MASTER BOT INSTANCE ---
master_bot = TelegramClient('master_bot', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# --- HELPER FUNCTIONS ---
async def send_notification(user_id, message, file_path=None):
    config = user_configs.get(user_id)
    if not config: return

    # --- PREPARE MESSAGE ---
    try:
        user = await master_bot.get_entity(user_id)
        first_name = user.first_name if user.first_name else "Hunter"
        header = f"**Notification for** [{first_name}](tg://user?id={user_id})"
    except:
        header = f"**Notification for** [User {user_id}](tg://user?id={user_id})"

    final_msg = f"{header}\n\n{message}"

    # 1. ALWAYS SEND TO DM (PRIVATE CHAT)
    try:
        if file_path:
            await master_bot.send_file(user_id, file_path, caption=final_msg)
        else:
            await master_bot.send_message(user_id, final_msg)
        logger.info(f"[NOTIFY] Sent to DM: {user_id}")
    except Exception as e:
        logger.error(f"[NOTIFY FAIL] DM {user_id}: {e}")

    # 2. IF ALERTS ON -> ALSO SEND TO GROUP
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

# --- ROBUST CLICKER WITH RETRY ---
async def robust_click(client, chat_id, msg_id, text_to_click):
    attempt = 1
    max_retries = 10
    
    while attempt <= max_retries:
        try:
            # Refresh message to get latest buttons
            msg = await client.get_messages(chat_id, ids=msg_id)
            
            if not msg or not msg.reply_markup:
                if attempt < max_retries:
                    await asyncio.sleep(1.0)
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

            # Attempt click
            await msg.click(target_index)
            logger.info(f"[CLICK] Clicked '{text_to_click}' on msg {msg_id}")
            await asyncio.sleep(uniform(0.5, 1.0)) 
            return True

        except FloodWaitError as e:
            logger.warning(f"[CLICK FLOOD] Waiting {e.seconds}s")
            await asyncio.sleep(e.seconds + 1)
            continue
            
        except MessageNotModifiedError:
            logger.info(f"[CLICK] Message not modified error (assumed success)")
            return True

        except Exception as e:
            logger.error(f"[CLICK ERROR] {e}")
            await asyncio.sleep(0.5)
            attempt += 1
            
    logger.error(f"[CLICK FAILED] Could not click '{text_to_click}' after {max_retries} attempts.")
    return False

# --- INTELLIGENT RETRY FOR /ENTER ---
async def send_enter_retry(client, user_id):
    """
    Sends /enter, waits 2s, checks if bot replied.
    If no reply (mode still 'SAFARI_INIT'), retries up to 5 times.
    """
    if user_id not in user_configs: return
    
    logger.info(f"[START] Attempting /enter sequence for {user_id}")
    
    for i in range(1, 6): # 5 attempts
        # Check current state before sending
        current_mode = user_configs[user_id]['mode']
        
        # STOP conditions: 
        # - SEARCHING: means reply received, success!
        # - STOPPED: means limit reached or error reply received.
        if current_mode == 'SEARCHING':
            logger.info(f"[START] {user_id} is already searching. Sequence Complete.")
            return True
        elif current_mode == 'STOPPED':
            logger.info(f"[START] {user_id} stopped (Limit/Error). Sequence Aborted.")
            return False

        try:
            # Send Command
            await client.send_message(HEXA_ID, "/enter")
            logger.info(f"[START] Sent /enter (Attempt {i}/5) for {user_id}")
            
            # WAIT 2 SECONDS FOR REPLY
            await asyncio.sleep(2.0)
            
            # CHECK IF REPLY RECEIVED (Mode changed?)
            new_mode = user_configs[user_id]['mode']
            
            if new_mode == 'SEARCHING':
                logger.info(f"[START] Success! {user_id} entered safari.")
                return True
            
            # If still 'SAFARI_INIT', loop continues to retry...
            
        except FloodWaitError as e:
            wait_time = e.seconds + 2
            logger.warning(f"[ENTER FLOOD] Waiting {wait_time}s")
            await asyncio.sleep(wait_time)
        except Exception as e:
            logger.error(f"[ENTER ERROR] {e}")
            await asyncio.sleep(2)
            
    logger.warning(f"[START FAILED] No reply for {user_id} after 5 attempts.")
    return False

# --- HUNT LOOP (2 SEC INTERVAL) ---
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
            await asyncio.sleep(2.0)
            continue

        try:
            msgs = await client.get_messages(chat_id, limit=1)
            if msgs:
                last_msg = msgs[0]
                if last_msg.sender_id == target_id:
                    if "wait" in last_msg.raw_text.lower():
                        await asyncio.sleep(2.0)
                        continue
            
            await client.send_message(chat_id, "/hunt")
            logger.info(f"[LOOP] Sent /hunt for {user_id}")
            
            for _ in range(20): 
                await asyncio.sleep(0.1)
                config = user_configs.get(user_id)
                if not config or not config.get('hunting'): return
                if config.get('mode') == 'ENGAGED': break 
            
            await asyncio.sleep(2.0)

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
        
        # --- EXIT CONDITIONS ---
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
        
        # --- AUTO-START CONDITION ---
        if "already in the" in text_lower and "safari zone" in text_lower:
            if config.get('mode') == 'SAFARI_INIT' or not config.get('hunting'):
                logger.info(f"[INIT] 'Already in Safari' detected for {user_id}. Auto-starting.")
                config['hunting'] = True
                config['mode'] = 'SEARCHING'
                await send_notification(user_id, "[+] **Resumed Safari Session!**")
                asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return

        if not config.get('hunting') and config.get('mode') != 'ENGAGED': return

        # --- SHINY INDICATOR ---
        if "✨ shiny found" in text_lower:
             update_stat(user_id, 'total_shiny')
             logger.info(f"[SHINY] Shiny indicator found for {user_id}!")
             await send_notification(user_id, "★ **SHINY DETECTED!**\nAuto-catching process continues...")

        # --- CATCH LOGIC ---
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

        # --- BATTLE LOGIC ---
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
            await robust_click(client, HEXA_ID, msg_id, "Throw Ball")
            return

        # --- SPAWN LOGIC ---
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
                    await asyncio.sleep(uniform(1.0, 2.0))
                    await robust_click(client, HEXA_ID, msg_id, "Engage")
                else:
                    logger.info(f"[SKIP] {pokemon_name} ignored.")
            return

    @client.on(events.NewMessage(chats=HEXA_ID))
    async def msg_handler(event):
        if re.search(r"welcome to the .*? safari zone", event.raw_text.lower()):
            user_configs[user_id]['hunting'] = True
            # THIS TRIGGER SIGNALS SUCCESS FOR /ENTER
            user_configs[user_id]['mode'] = 'SEARCHING' 
            logger.info(f"[INIT] Welcome msg detected for {user_id}")
            asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return
        await process_safari_message(event)

    @client.on(events.MessageEdited(chats=HEXA_ID))
    async def edit_handler(event):
        await process_safari_message(event)

    await client.run_until_disconnected()

# ================= COMMANDS & UI =================

@master_bot.on(events.NewMessage(pattern='/safari'))
async def cmd_safari(event):
    uid = event.sender_id
    if uid not in user_configs: return await event.reply("(!) Please /login first.")
    
    # SAFETY: Check if client exists
    if uid not in user_clients:
        return await event.reply("(!) Client not connected. Try to /logout then /login.")

    user_configs[uid]['hunting'] = True
    user_configs[uid]['mode'] = 'SAFARI_INIT'
    logger.info(f"[CMD] /safari by {uid}")
    await event.reply("■ **Safari Started!**\nInitiating sequence...")
    asyncio.create_task(send_enter_retry(user_clients[uid], uid))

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
        
        # Save Session
        sess = client.session.save()
        cursor = db.cursor()
        now = datetime.now().isoformat()
        cursor.execute("INSERT OR REPLACE INTO users (user_id, session, poke_list, ball, start_time) VALUES (?, ?, ?, ?, ?)", 
                       (sender, sess, json.dumps(DEFAULT_LIST), "Safari Ball", now))
        db.commit()
        
        # Update Memory
        user_configs[sender] = {'list': DEFAULT_LIST, 'ball': "Safari Ball", 'hunting': False, 'mode': 'STOPPED',
                                'stats': {'total_caught': 0, 'total_fled': 0, 'total_matched':0, 'total_shiny': 0}, 
                                'notification_status': 0, 'group_id': 0}
        
        # Start Client
        asyncio.create_task(run_userbot(sender, sess))
        logger.info(f"[LOGIN] User {sender} logged in.")
        await conv.send_message("[+] **Logged in successfully.**")

        # --- OWNER ALERT ---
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

    msg = await event.reply("⏳ **Logging out...**")

    # 1. Disconnect Client (Clean up network)
    if uid in user_clients:
        try:
            await user_clients[uid].disconnect()
            del user_clients[uid]
        except Exception as e:
            logger.error(f"Error disconnecting {uid}: {e}")
            # Continue anyway to ensure DB is wiped

    # 2. Delete from Database (Permanent Removal)
    cursor = db.cursor()
    cursor.execute("DELETE FROM users WHERE user_id = ?", (uid,))
    db.commit()

    # 3. Clear from Memory (RAM)
    if uid in user_configs:
        del user_configs[uid]

    logger.info(f"[LOGOUT] User {uid} data completely wiped.")
    await msg.edit("[-] **Logged Out Successfully.**\n\n"
                   "• Session Terminated\n"
                   "• Database Data Deleted\n"
                   "• Configs Removed\n\n"
                   "You can /login again anytime.")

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

    # UPDATED UI: LOG FORMAT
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
    skipped_users = []
    
    for uid, config in user_configs.items():
        # [FIX] Safety Check: Only try if client is connected
        if uid in user_clients:
            if not config['hunting']:
                config['hunting'] = True
                config['mode'] = 'SAFARI_INIT'
                count += 1
                # [APPLY RETRY WITH UID]
                asyncio.create_task(send_enter_retry(user_clients[uid], uid))
        else:
            # Add to skipped list with reason
            skipped_users.append(f"`{uid}` (Disconnected)")
            logger.warning(f"[SKIP] User {uid} has config but no active client.")

    # Prepare Status Message
    msg = f">>> **Force Started** {count} bots."
    
    if skipped_users:
        msg += f"\n\n⚠️ **Skipped ({len(skipped_users)}):**\n" + "\n".join([f"• {u}" for u in skipped_users])
    else:
        msg += "\n(All active users started successfully)"

    logger.info(f"[OWNER] Force started {count} bots. Skipped {len(skipped_users)}.")
    await event.reply(msg)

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

# ================= DATABASE BACKUP & RESTORE =================

@master_bot.on(events.NewMessage(pattern='/fullexport'))
async def cmd_fullexport(event):
    if event.sender_id != OWNER_ID: return
    
    # 1. Fetch all data from DB
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    columns = [description[0] for description in cursor.description]
    rows = cursor.fetchall()
    
    # 2. Convert to list of dicts
    data = [dict(zip(columns, row)) for row in rows]
    json_data = json.dumps(data, indent=4)
    
    # 3. Zip it (securely)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        zip_file.writestr("hexabot_data.json", json_data)
    zip_buffer.seek(0)
    zip_buffer.name = f"hexabot_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"
    
    logger.info(f"[OWNER] Full database export generated.")
    await event.reply("[SAVE] **Full Database Backup (ZIP):**\nContains active sessions and configs.", file=zip_buffer)

@master_bot.on(events.NewMessage(pattern='/fullimport'))
async def cmd_fullimport(event):
    if event.sender_id != OWNER_ID: return
    if not event.is_reply: return await event.reply("(!) Reply to a ZIP file.")
    reply = await event.get_reply_message()
    if not reply.document: return await event.reply("(!) No file found.")
    
    status_msg = await event.reply("⏳ **Restoring Database...**")
    
    try:
        # 1. Download and Extract
        file_bytes = await reply.download_media(bytes)
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
            with z.open("hexabot_data.json") as f:
                users = json.load(f)
        
        cursor = db.cursor()
        count = 0
        restored_clients = 0
        
        for u in users:
            uid = u['user_id']
            
            # 2. IMPORTANT: Disconnect existing client if running (Clean Slate)
            if uid in user_clients:
                try:
                    await user_clients[uid].disconnect()
                    del user_clients[uid]
                except Exception as e:
                    logger.warning(f"[IMPORT] Error disconnecting {uid}: {e}")

            # 3. Update Database (Restore Session)
            # We use INSERT OR REPLACE to overwrite existing data with backup data
            cursor.execute("""INSERT OR REPLACE INTO users 
                              (user_id, session, poke_list, ball, total_matched, total_caught, total_fled, total_shiny, start_time, notification_status, group_id) 
                              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", 
                           (uid, u['session'], u['poke_list'], u['ball'], 
                            u['total_matched'], u['total_caught'], u['total_fled'], u.get('total_shiny', 0),
                            u['start_time'], u['notification_status'], u['group_id']))
            
            # 4. Update Memory Config
            try: current_list = json.loads(u['poke_list'])
            except: current_list = DEFAULT_LIST
            
            user_configs[uid] = {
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

            # 5. AUTO-CONNECT (The "No Login Needed" Magic)
            # We immediately start the client using the session string from the backup
            asyncio.create_task(run_userbot(uid, u['session']))
            restored_clients += 1
            count += 1

        db.commit()
        logger.info(f"[OWNER] Database imported. Restored {count} users.")
        await status_msg.edit(f"[RESTORE] **Import Complete!**\n\n"
                              f"✅ **Users Restored:** {count}\n"
                              f"⚡ **Auto-Connected:** {restored_clients}\n"
                              f"Sessions are active. No login required.")
        
    except Exception as e:
        logger.error(f"Import Error: {e}")
        await status_msg.edit(f"[ERR] **Import Failed:**\n`{str(e)}`")

@master_bot.on(events.NewMessage(pattern=r'/schedule (on|off|status)'))
async def cmd_schedule_toggle(event):
    if event.sender_id != OWNER_ID: return
    arg = event.pattern_match.group(1).lower()
    if arg == 'status':
        msg = (f"[TIME] **Scheduler Status (IST)**\n"
               f"Status: {'[ON] Active' if scheduler_settings['active'] else '[OFF] Inactive'}\n"
               f"Start: `{scheduler_settings['start_time']}`\n"
               f"Stats Reset: `05:00 AM IST`")
        return await event.reply(msg)
    
    scheduler_settings['active'] = (arg == 'on')
    logger.info(f"[OWNER] Scheduler set to {arg}")
    await event.reply(f"[TIME] Scheduler turned **{arg.upper()}**.")

@master_bot.on(events.NewMessage(pattern=r'/schedule_start (.+)'))
async def cmd_sched_start(event):
    if event.sender_id != OWNER_ID: return
    time_str = event.pattern_match.group(1).strip().upper()
    try:
        datetime.strptime(time_str, "%I:%M %p")
        scheduler_settings['start_time'] = time_str
        logger.info(f"[OWNER] Scheduler start time set to {time_str}")
        await event.reply(f"[TIME] Start time set to: `{time_str}` (IST)")
    except ValueError:
        await event.reply("(!) Invalid Format. Use `HH:MM AM/PM`")

# --- HELP MENU (Help Only) ---
@master_bot.on(events.NewMessage(pattern='/help'))
async def cmd_help(event):
    # Public Help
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
        "» /logout - Delete session data\n\n"
        "⎔ **Alerts**\n"
        "» /gc - Set notification group\n"
        "» /alert - Toggle Group Broadcasts\n"
    )
    
    # Owner Append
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

# --- SCHEDULER TASK (5 AM RESET + START ONLY) ---
async def scheduler_loop():
    while True:
        now_ist = datetime.now(IST)
        time_str = now_ist.strftime("%I:%M %p")
        
        # 1. Stats Auto-Reset at 5:00 AM IST
        if now_ist.hour == 5 and now_ist.minute == 0:
            today_str = now_ist.strftime("%Y-%m-%d")
            if scheduler_settings.get('last_reset') != today_str:
                reset_daily_stats()
                scheduler_settings['last_reset'] = today_str
                logger.info("Executed 5 AM Stats Reset.")

        # 2. Activity Scheduler (Start Only - IST)
        if scheduler_settings['active']:
            if time_str == scheduler_settings['start_time']:
                logger.info("[SCHEDULER] Triggering Auto-Start...")
                for uid, config in user_configs.items():
                    # [FIX] Safety Check: Only start connected clients
                    if uid in user_clients:
                        if not config['hunting']:
                            config['hunting'] = True
                            config['mode'] = 'SAFARI_INIT'
                            # [APPLY RETRY WITH UID]
                            asyncio.create_task(send_enter_retry(user_clients[uid], uid))
                await asyncio.sleep(61)
        
        await asyncio.sleep(20)

# --- MAIN ---
async def main():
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
        asyncio.create_task(run_userbot(uid, data['session']))
    
    asyncio.create_task(scheduler_loop())
    logger.info("Bot started.")
    await master_bot.run_until_disconnected()

if __name__ == '__main__':
    master_bot.loop.run_until_complete(main())
