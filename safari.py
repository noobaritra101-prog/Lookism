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
    SessionPasswordNeededError, MessageNotModifiedError, FloodWaitError,
    PhoneNumberInvalidError, PhoneCodeInvalidError
)
from aiohttp import web

# --- CONFIGURATION ---
API_ID = 26759620
API_HASH = 'e5c2cfff7011b7fee949ed8293bafde8'
BOT_TOKEN = '8099194577:AAEbWefIon2GS0f6xLSFietyaJuE3nxyw2g'
OWNER_ID = 5716292610
ADMIN_PASSWORD = "my_secret_admin_password_123" 
HEXA_ID = "HeXamonbot"
WEBSITE_URL = "https://courageous-figolla-9d4f2b.netlify.app" 

DEFAULT_LIST = ["Mewtwo","Lugia","Ho-Oh","Celebi","Latias","Latios","Kyogre","Groudon","Rayquaza","Jirachi","Deoxys","Dialga","Palkia","Regigigas","Giratina","Cresselia","Darkrai","Shaymin","Arceus","Victini","Reshiram","Zekrom","Kyurem","Keldeo","Genesect","Xerneas","Yveltal","Zygarde","Hoopa","Cosmog","Cosmoem","Solgaleo","Lunala","Necrozma","Magearna","Marshadow","Zeraora","Meltan","Melmetal","Zacian","Zamazenta","Eternatus","Kubfu","Urshifu","Glastrier","Spectrier","Calyrex","Enamorus"]
LOG_FILE = "safari_bot.log"
IST = timezone(timedelta(hours=5, minutes=30))

# --- LOGGING ---
logging.getLogger('aiohttp.access').setLevel(logging.WARNING) 
logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO, handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler()])
logger = logging.getLogger(__name__)

# --- GLOBAL VARS ---
user_clients = {}
user_configs = {}
user_tasks = {}
temp_clients = {}
fleet_status = {} 
scheduler_settings = {'active': False, 'start_time': "10:00 AM", 'last_reset': None}

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('hexabot.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, session TEXT, poke_list TEXT, ball TEXT, total_matched INTEGER DEFAULT 0, total_caught INTEGER DEFAULT 0, total_fled INTEGER DEFAULT 0, total_shiny INTEGER DEFAULT 0, start_time TEXT, notification_status INTEGER DEFAULT 0, group_id INTEGER DEFAULT 0)''')
    try: 
        cursor.execute("ALTER TABLE users ADD COLUMN daily_limit_reached INTEGER DEFAULT 0")
    except: pass
    try: 
        cursor.execute("ALTER TABLE users ADD COLUMN schedule_active INTEGER DEFAULT 0")
    except: pass
    try: 
        cursor.execute("ALTER TABLE users ADD COLUMN schedule_time TEXT DEFAULT '10:00 AM'")
    except: pass
    cursor.execute('''CREATE TABLE IF NOT EXISTS alts (main_id INTEGER, alt_id INTEGER, status TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS catches (id INTEGER PRIMARY KEY AUTOINCREMENT, main_id INTEGER, caught_by TEXT, pokemon TEXT, shiny INTEGER, timestamp TEXT)''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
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

def log_catch(main_id, caught_by_name, pokemon, shiny):
    cursor = db.cursor()
    now = datetime.now(IST).strftime("%I:%M %p")
    cursor.execute("INSERT INTO catches (main_id, caught_by, pokemon, shiny, timestamp) VALUES (?, ?, ?, ?, ?)", (main_id, caught_by_name, pokemon, 1 if shiny else 0, now))
    db.commit()

def mark_limit_reached(user_id):
    cursor = db.cursor()
    cursor.execute("UPDATE users SET daily_limit_reached = 1 WHERE user_id = ?", (user_id,))
    db.commit()
    if user_id in user_configs: 
        user_configs[user_id]['limit_reached'] = True

def update_db_list(user_id, new_list):
    cursor = db.cursor()
    cursor.execute("UPDATE users SET poke_list = ? WHERE user_id = ?", (json.dumps(new_list), user_id))
    db.commit()

def reset_daily_stats():
    cursor = db.cursor()
    cursor.execute("UPDATE users SET total_matched=0, total_caught=0, total_fled=0, total_shiny=0, daily_limit_reached=0")
    cursor.execute("DELETE FROM catches") 
    db.commit()
    for uid in user_configs:
        user_configs[uid]['stats'] = {'total_caught': 0, 'total_fled': 0, 'total_matched': 0, 'total_shiny': 0}
        user_configs[uid]['limit_reached'] = False
    logger.info("[MAINTENANCE] Daily stats and limits reset complete.")

def get_setting(key, default_value):
    cursor = db.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    res = cursor.fetchone()
    return res[0] if res else default_value

def set_setting(key, value):
    db.cursor().execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    db.commit()

# --- MASTER BOT INSTANCE ---
master_bot = TelegramClient('master_bot', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# --- 5-ACCOUNT MULTI-THREADED FLEET QUEUE MANAGER ---
def get_fleet_members(main_id):
    cursor = db.cursor()
    cursor.execute("SELECT alt_id FROM alts WHERE main_id = ? AND status = 'approved'", (main_id,))
    alts = [row[0] for row in cursor.fetchall()]
    return [main_id] + alts

def get_main_for_alt(alt_id):
    cursor = db.cursor()
    cursor.execute("SELECT main_id FROM alts WHERE alt_id = ? AND status = 'approved'", (alt_id,))
    res = cursor.fetchone()
    return res[0] if res else alt_id 

async def advance_queue(main_id):
    if not fleet_status.get(main_id, False): 
        return 
    
    fleet = get_fleet_members(main_id)
    
    # Count how many accounts are currently actively hunting
    active_hunters = [uid for uid in fleet if uid in user_configs and user_configs[uid].get('hunting', False) and not user_configs[uid].get('limit_reached', False)]
    
    # We want exactly 5 accounts running simultaneously
    slots_to_fill = 5 - len(active_hunters)
    if slots_to_fill <= 0: 
        return 
        
    started_names = []
    for uid in fleet:
        if slots_to_fill <= 0: 
            break
        
        config = user_configs.get(uid)
        if config and not config.get('limit_reached', False) and not config.get('hunting', False):
            logger.info(f"[FLEET {main_id}] Advancing queue. Starting account: {uid}")
            config['hunting'] = True
            config['mode'] = 'SAFARI_INIT'
            if uid in user_clients: 
                asyncio.create_task(auto_enter_loop(user_clients[uid], uid))
            
            name = config.get('account_name', f"Account {uid}")
            started_names.append(name)
            slots_to_fill -= 1

    if started_names:
        names_str = ", ".join([f"**{n}**" for n in started_names])
        try: 
            await master_bot.send_message(main_id, f"🔄 **Queue Auto-Advance:**\nStarted hunting on: {names_str}.")
        except: 
            pass
        
    all_done = all(user_configs.get(uid, {}).get('limit_reached', False) for uid in fleet if uid in user_configs)
    if all_done and fleet_status.get(main_id, False):
        logger.info(f"[FLEET {main_id}] All accounts hit daily limit. Stopping queue.")
        fleet_status[main_id] = False
        try: 
            await master_bot.send_message(main_id, "✅ **Fleet Complete:**\nAll accounts have reached their daily limits! Queue stopped.")
        except: 
            pass

async def send_notification(user_id, message, file_path=None):
    config = user_configs.get(user_id)
    if not config: return
    try: 
        await master_bot.send_message(user_id, message, file=file_path)
    except: 
        pass
    
    group_id = config.get('group_id')
    if config.get('notification_status') == 1 and group_id and group_id != 0:
        try: 
            await master_bot.send_message(group_id, message, file=file_path)
        except: 
            pass

# --- FASTER & STRONGER ROBUST CLICKER ---
async def robust_click(client, chat_id, msg_id, text_to_click):
    for attempt in range(6):
        try:
            msg = await client.get_messages(chat_id, ids=msg_id)
            if not msg or not msg.reply_markup:
                await asyncio.sleep(0.5)
                continue 
            
            btns = [b for row in msg.reply_markup.rows for b in row.buttons]
            idx = next((i for i, b in enumerate(btns) if text_to_click.lower() in b.text.lower()), -1)
            
            if idx == -1: 
                await asyncio.sleep(0.5)
                continue
            
            await msg.click(idx)
            await asyncio.sleep(uniform(0.2, 0.5)) 
            return True
        except FloodWaitError as e: 
            await asyncio.sleep(e.seconds + 1.0)
        except: 
            await asyncio.sleep(0.5)
    return False

async def auto_enter_loop(client, uid):
    for i in range(10):
        config = user_configs.get(uid)
        if not config or not config.get('hunting') or config.get('mode') != 'SAFARI_INIT': 
            return
        try: 
            await client.send_message(HEXA_ID, "/enter")
        except: 
            pass
        await asyncio.sleep(4) 

# --- HIGH-SPEED HUNT LOOP ---
async def send_hunt_loop(client, chat_id, user_id):
    try: 
        target_id = chat_id if not isinstance(chat_id, str) else (await client.get_entity(chat_id)).id
    except: 
        return
    
    await asyncio.sleep(0.5)
    
    while True:
        if user_id not in user_configs: 
            return
        config = user_configs[user_id]
        if not config.get('hunting'): 
            return 
            
        # SMART 1-MINUTE RECOVERY
        if config.get('mode') == 'ENGAGED':
            if time.time() - config.get('engage_time', 0) > 60:
                logger.info(f"[RECOVERY] {user_id} stuck in ENGAGED for 60s.")
                try:
                    msgs = await client.get_messages(chat_id, limit=2)
                    action_taken = False
                    for msg in msgs:
                        if msg.reply_markup:
                            btn_text = " ".join([b.text.lower() for r in msg.reply_markup.rows for b in r.buttons])
                            if "ball" in btn_text:
                                config['engage_time'] = time.time()
                                await robust_click(client, chat_id, msg.id, "ball")
                                action_taken = True
                                break
                            elif "engage" in btn_text:
                                config['engage_time'] = time.time()
                                await robust_click(client, chat_id, msg.id, "engage")
                                action_taken = True
                                break
                    if not action_taken: 
                        config['mode'] = 'SEARCHING'
                except: 
                    config['mode'] = 'SEARCHING'
            else:
                await asyncio.sleep(1.0)
            continue

        try:
            msgs = await client.get_messages(chat_id, limit=1)
            if msgs and msgs[0].sender_id == target_id and "wait" in msgs[0].raw_text.lower():
                await asyncio.sleep(uniform(1.5, 2.5))
                continue 
            
            await client.send_message(chat_id, "/hunt")
            
            for _ in range(15): 
                await asyncio.sleep(0.1)
                if not user_configs.get(user_id, {}).get('hunting'): 
                    return
                if user_configs.get(user_id, {}).get('mode') == 'ENGAGED': 
                    break 
            
            if config.get('mode') != 'ENGAGED': 
                await asyncio.sleep(uniform(1.5, 2.0)) 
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
    except Exception as e: 
        return logger.error(f"FATAL {user_id}: {e}")

    try: 
        me = await client.get_me()
        my_name = me.first_name if (me and me.first_name) else f"User {user_id}"
    except: 
        my_name = f"User {user_id}"
        
    if user_id in user_configs: 
        user_configs[user_id]['account_name'] = my_name

    async def process_safari_message(event):
        config = user_configs.get(user_id)
        if not config: return
        
        text = event.raw_text
        text_lower = event.raw_text.lower()
        msg_id = event.message.id
        main_id = get_main_for_alt(user_id) 
        
        if not config.get('hunting'):
            if "already in the" in text_lower and "safari zone" in text_lower: 
                pass 
            else: 
                return 

        if any(x in text_lower for x in ["already played the safari game today", "daily hunt limit reached", "run out of safari balls"]):
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            mark_limit_reached(user_id)
            logger.info(f"[STOP] Daily limit for {user_id}")
            await send_notification(user_id, f"[!] **Limit Reached for `{my_name}`.**")
            await advance_queue(main_id) 
            return

        if "safari game has finished" in text_lower:
            config['hunting'] = False
            config['mode'] = 'STOPPED'
            return await send_notification(user_id, "[!] **Session Finished!**")
        
        if "already in the" in text_lower and "safari zone" in text_lower:
            if config.get('mode') == 'SAFARI_INIT' or not config.get('hunting'):
                config['hunting'] = True
                config['mode'] = 'SEARCHING'
                asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return

        if "✨ shiny found" in text_lower:
             update_stat(user_id, 'total_shiny')
             await send_notification(user_id, "★ **SHINY DETECTED!**\nAuto-catching process continues...")

        if "caught a wild" in text_lower:
            match = re.search(r"caught\s+a\s+wild\s+(.+?)[\.!]", text, re.IGNORECASE | re.DOTALL)
            poke_name = match.group(1).replace('\n', '').strip() if match else "Pokemon"
            is_shiny = "✨" in text_lower
            
            update_stat(user_id, 'total_caught')
            log_catch(main_id, my_name, poke_name, is_shiny) 
            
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
            config['mode'] = 'SEARCHING' 
            return

        # --- BATTLE DETECTION ---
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
            if "failed" in text_lower or "broke free" in text_lower or "almost" in text_lower: 
                await asyncio.sleep(uniform(1.2, 2.0)) 
            else: 
                await asyncio.sleep(uniform(2.2, 3.5)) 
            
            config['mode'] = 'ENGAGED'
            config['engage_time'] = time.time() 
            
            # ATTEMPT 1: Throw ball
            click_success = await robust_click(client, HEXA_ID, msg_id, "Throw ball")
            
            # ATTEMPT 2 (Failsafe): If exact "Throw ball" fails, try just "ball"
            if not click_success: 
                await robust_click(client, HEXA_ID, msg_id, "ball")
            return

        if "appeared!" in text:
            if "limit:" in text_lower:
                 match = re.search(r"limit:\s*(\d+)/(\d+)", text_lower)
                 if match and int(match.group(1)) >= int(match.group(2)):
                    config['hunting'] = False
                    mark_limit_reached(user_id)
                    await advance_queue(main_id)
                    return 

            match = re.search(r"wild\s+(.+?)\s+\(Lv", text, re.IGNORECASE)
            if match:
                pokemon_name = match.group(1).strip()
                is_shiny = "✨" in text
                target_found = False
                
                if is_shiny: 
                    target_found = True
                    update_stat(user_id, 'total_shiny')
                    await send_notification(user_id, f"★ **SHINY DETECTED: {pokemon_name}**\nAuto-Catching...")
                else:
                    for p in config['list']:
                        if p.strip().lower() in pokemon_name.lower(): 
                            target_found = True
                            break
                            
                if target_found:
                    update_stat(user_id, 'total_matched')
                    config['mode'] = 'ENGAGED'
                    config['engage_time'] = time.time() 
                    await asyncio.sleep(uniform(0.4, 0.8))
                    
                    await robust_click(client, HEXA_ID, msg_id, "Engage")
            return

    @client.on(events.NewMessage(chats=HEXA_ID))
    async def msg_handler(event):
        if "welcome to the" in event.raw_text.lower() and "safari zone" in event.raw_text.lower():
            user_configs[user_id]['hunting'] = True
            user_configs[user_id]['mode'] = 'SEARCHING'
            asyncio.create_task(send_hunt_loop(client, HEXA_ID, user_id))
            return
        await process_safari_message(event)

    @client.on(events.MessageEdited(chats=HEXA_ID))
    async def edit_handler(event): 
        await process_safari_message(event)

    try: 
        await client.run_until_disconnected()
    except asyncio.CancelledError: 
        pass
    finally: 
        await client.disconnect()

# ================= ALL-IN-ONE WEB API BRIDGE =================

@web.middleware
async def cors_middleware(request, handler):
    if request.method == 'OPTIONS': 
        return web.Response(headers={'Access-Control-Allow-Origin': '*','Access-Control-Allow-Methods': 'POST, GET, OPTIONS','Access-Control-Allow-Headers': 'Content-Type, Authorization',})
    try: 
        response = await handler(request)
        response.headers['Access-Control-Allow-Origin'] = '*'
        return response
    except web.HTTPException as exc: 
        exc.headers['Access-Control-Allow-Origin'] = '*'
        raise

async def finalize_login(user_id, session_str):
    cursor = db.cursor()
    cursor.execute("INSERT OR REPLACE INTO users (user_id, session, poke_list, ball, start_time, schedule_active, schedule_time) VALUES (?, ?, ?, ?, ?, ?, ?)", (user_id, session_str, json.dumps(DEFAULT_LIST), "Safari Ball", datetime.now().isoformat(), 0, "10:00 AM"))
    db.commit()
    user_configs[user_id] = {'list': DEFAULT_LIST, 'ball': "Safari Ball", 'hunting': False, 'mode': 'STOPPED', 'limit_reached': False, 'schedule_active': False, 'schedule_time': '10:00 AM', 'stats': {'total_caught': 0, 'total_fled': 0, 'total_matched':0, 'total_shiny': 0}, 'notification_status': 0, 'group_id': 0, 'account_name': f"User {user_id}"}
    user_tasks[user_id] = asyncio.create_task(run_userbot(user_id, session_str))
    try: 
        await master_bot.send_message(user_id, "[+] **Website Login Successful!**")
    except: 
        pass

async def api_start(request):
    phone = (await request.json()).get('phone', '').strip()
    client = TelegramClient(StringSession(), API_ID, API_HASH)
    await client.connect()
    try: 
        await client.send_code_request(phone)
        temp_clients[phone] = client
        return web.json_response({"success": True})
    except Exception as e: 
        return web.json_response({"success": False, "message": str(e)})

async def api_verify_otp(request):
    data = await request.json()
    phone = data.get('phone', '').strip()
    code = data.get('code', '').strip()
    uid = int(data.get('uid'))
    
    if phone not in temp_clients: 
        return web.json_response({"success": False, "message": "Session expired."})
    try:
        await temp_clients[phone].sign_in(phone, code)
        sess = temp_clients[phone].session.save()
        await temp_clients[phone].disconnect()
        del temp_clients[phone]
        await finalize_login(uid, sess)
        return web.json_response({"success": True})
    except SessionPasswordNeededError: 
        return web.json_response({"success": True, "step": "password"})
    except Exception as e: 
        return web.json_response({"success": False, "message": str(e)})

async def api_verify_password(request):
    data = await request.json()
    phone = data.get('phone', '').strip()
    pwd = data.get('password', '').strip()
    uid = int(data.get('uid'))
    
    if phone not in temp_clients: 
        return web.json_response({"success": False, "message": "Session expired."})
    try:
        await temp_clients[phone].sign_in(password=pwd)
        sess = temp_clients[phone].session.save()
        await temp_clients[phone].disconnect()
        del temp_clients[phone]
        await finalize_login(uid, sess)
        return web.json_response({"success": True})
    except: 
        return web.json_response({"success": False, "message": "Wrong password."})

async def api_user_data(request):
    uid = int(request.query.get('uid', 0))
    if uid not in user_configs: 
        return web.json_response({"success": False})
    
    main_id = get_main_for_alt(uid)
    is_main = (main_id == uid)
    
    fleet = get_fleet_members(main_id)
    queue_data = []
    active_names = []
    fleet_matched = 0
    fleet_caught = 0
    fleet_fled = 0
    
    for member_id in fleet:
        status = "Waiting"
        name = user_configs.get(member_id, {}).get('account_name', f"Account {member_id}")
        if member_id in user_configs:
            fleet_matched += user_configs[member_id]['stats']['total_matched']
            fleet_caught += user_configs[member_id]['stats']['total_caught']
            fleet_fled += user_configs[member_id]['stats']['total_fled']
            
            if user_configs[member_id]['limit_reached']: 
                status = "Limit Reached"
            elif user_configs[member_id]['hunting']: 
                status = "Hunting"
                active_names.append(name)
            else: 
                status = "Ready"
        queue_data.append({"id": member_id, "name": name, "status": status})

    cursor = db.cursor()
    cursor.execute("SELECT pokemon, caught_by, shiny FROM catches WHERE main_id = ? ORDER BY id DESC LIMIT 12", (main_id,))
    catches = [{"name": r[0], "caught_by": r[1], "shiny": bool(r[2])} for r in cursor.fetchall()]
    current_active_name = ", ".join(active_names) if active_names else "None"

    return web.json_response({
        "success": True, 
        "queue_active": fleet_status.get(main_id, False), 
        "current_active_name": current_active_name, 
        "queue": queue_data, 
        "catches": catches, 
        "is_main": is_main, 
        "main_id": main_id,
        "schedule_active": user_configs[main_id].get('schedule_active', False) if main_id in user_configs else False,
        "schedule_time": user_configs[main_id].get('schedule_time', '10:00 AM') if main_id in user_configs else "10:00 AM",
        "fleet_stats": { "matched": fleet_matched, "caught": fleet_caught, "fled": fleet_fled }
    })

async def api_user_queue_control(request):
    data = await request.json()
    uid = int(data.get('uid'))
    action = data.get('action')
    main_id = get_main_for_alt(uid)
    
    if action == 'start':
        fleet_status[main_id] = True
        await advance_queue(main_id)
    elif action == 'stop':
        fleet_status[main_id] = False
        for member_id in get_fleet_members(main_id):
            if member_id in user_configs: 
                user_configs[member_id]['hunting'] = False
                user_configs[member_id]['mode'] = 'STOPPED'
    return web.json_response({"success": True})

async def api_user_schedule(request):
    data = await request.json()
    uid = int(data.get('uid'))
    schedule_active = data.get('schedule_active')
    schedule_time = data.get('schedule_time')
    
    if uid not in user_configs: 
        return web.json_response({"success": False})
    if get_main_for_alt(uid) != uid: 
        return web.json_response({"success": False, "message": "Only main account can set schedule"})
    
    cursor = db.cursor()
    cursor.execute("UPDATE users SET schedule_active = ?, schedule_time = ? WHERE user_id = ?", (int(schedule_active), schedule_time, uid))
    db.commit()
    
    user_configs[uid]['schedule_active'] = schedule_active
    user_configs[uid]['schedule_time'] = schedule_time
    return web.json_response({"success": True})

async def api_available_alts(request):
    uid = int(request.query.get('uid', 0))
    cursor = db.cursor()
    
    cursor.execute("SELECT user_id FROM users WHERE user_id != ?", (uid,))
    all_users = [r[0] for r in cursor.fetchall()]
    
    cursor.execute("SELECT alt_id FROM alts WHERE status IN ('approved', 'pending')")
    all_alts = [r[0] for r in cursor.fetchall()]
    
    cursor.execute("SELECT main_id FROM alts WHERE status IN ('approved', 'pending')")
    all_mains = [r[0] for r in cursor.fetchall()]
    
    available = []
    for u in all_users:
        if u not in all_alts and u not in all_mains:
            name = user_configs.get(u, {}).get('account_name', f"User {u}")
            available.append({"id": u, "name": name})
            
    return web.json_response({"success": True, "available": available})

async def api_user_invite(request):
    data = await request.json()
    main_uid = int(data.get('main_uid'))
    alt_uid = int(data.get('alt_uid'))
    
    if main_uid == alt_uid: 
        return web.json_response({"success": False, "message": "You cannot invite yourself!"})
        
    cursor = db.cursor()
    cursor.execute("SELECT * FROM alts WHERE alt_id = ?", (alt_uid,))
    if cursor.fetchone(): 
        return web.json_response({"success": False, "message": "Account is already an Alt in a fleet."})
        
    cursor.execute("SELECT * FROM alts WHERE main_id = ?", (alt_uid,))
    if cursor.fetchone(): 
        return web.json_response({"success": False, "message": "Account is a Fleet Master and cannot become an Alt."})
        
    cursor.execute("SELECT * FROM alts WHERE alt_id = ?", (main_uid,))
    if cursor.fetchone(): 
        return web.json_response({"success": False, "message": "You are an Alt account. You cannot start a fleet."})

    cursor.execute("INSERT INTO alts (main_id, alt_id, status) VALUES (?, ?, 'pending')", (main_uid, alt_uid))
    db.commit()
    
    main_name = user_configs.get(main_uid, {}).get('account_name', f"User {main_uid}")
    
    try: 
        buttons = [[Button.inline("✅ Accept", data=f"inv_acc_{main_uid}"), Button.inline("❌ Reject", data=f"inv_rej_{main_uid}")]]
        await master_bot.send_message(alt_uid, f"🔗 **Fleet Invite!**\n\n**{main_name}** wants to link your account as their alternate account. Do you agree?", buttons=buttons)
        return web.json_response({"success": True})
    except: 
        return web.json_response({"success": False, "message": "Failed to send invite."})

# --- REMOVE ALT (KICK OR LEAVE) ENDPOINT ---
async def api_user_remove_alt(request):
    data = await request.json()
    uid = int(data.get('uid'))
    target_id = int(data.get('target_id'))
    
    cursor = db.cursor()
    if uid == target_id:
        cursor.execute("SELECT main_id FROM alts WHERE alt_id = ?", (uid,))
        res = cursor.fetchone()
        if res:
            main_id = res[0]
            cursor.execute("DELETE FROM alts WHERE alt_id = ?", (uid,))
            db.commit()
            
            # Fetch the Alt's name for the notification
            alt_name = user_configs.get(uid, {}).get('account_name', f"User {uid}")
            
            if uid in user_configs: 
                user_configs[uid]['hunting'] = False
                user_configs[uid]['mode'] = 'STOPPED'
            try: 
                await master_bot.send_message(main_id, f"🚪 **Fleet Update:** {alt_name} has left your fleet.")
            except: 
                pass
    else:
        cursor.execute("DELETE FROM alts WHERE main_id = ? AND alt_id = ?", (uid, target_id))
        db.commit()
        if target_id in user_configs: 
            user_configs[target_id]['hunting'] = False
            user_configs[target_id]['mode'] = 'STOPPED'
        try: 
            await master_bot.send_message(target_id, f"👢 **Fleet Update:** You have been removed from the fleet by the Main account.")
        except: 
            pass

    return web.json_response({"success": True})
    
async def api_admin_stats(request):
    if request.headers.get('Authorization') != ADMIN_PASSWORD: 
        return web.json_response({"error": "Unauthorized"}, status=401)
    
    total_users = len(user_configs)
    active_users = sum(1 for u in user_configs.values() if u['hunting'])
    total_caught = sum(u['stats']['total_caught'] for u in user_configs.values())
    
    return web.json_response({"success": True, "total_users": total_users, "active_users": active_users, "total_caught": total_caught, "scheduler": scheduler_settings['active'], "start_time": scheduler_settings['start_time']})

async def api_admin_logs(request):
    if request.headers.get('Authorization') != ADMIN_PASSWORD: 
        return web.json_response({"error": "Unauthorized"}, status=401)
    try: 
        with open(LOG_FILE, 'r') as f:
            logs = "".join(f.readlines()[-50:])
        return web.json_response({"success": True, "logs": logs})
    except Exception as e: 
        return web.json_response({"success": False, "error": str(e)})

async def start_web_server():
    app = web.Application(middlewares=[cors_middleware])
    app.router.add_post('/api/start', api_start)
    app.router.add_post('/api/verify_otp', api_verify_otp)
    app.router.add_post('/api/verify_password', api_verify_password)
    app.router.add_get('/api/user/data', api_user_data)
    app.router.add_post('/api/user/queue_control', api_user_queue_control)
    app.router.add_post('/api/user/schedule', api_user_schedule)
    app.router.add_get('/api/user/available_alts', api_available_alts)
    app.router.add_post('/api/user/invite_alt', api_user_invite)
    app.router.add_post('/api/user/remove_alt', api_user_remove_alt)
    app.router.add_get('/api/admin/stats', api_admin_stats)
    app.router.add_get('/api/admin/logs', api_admin_logs)
    
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get('PORT', 8080))
    await web.TCPSite(runner, '0.0.0.0', port).start()
    logger.info(f"[SYSTEM] Internal Web API listening on port {port}")

# ================= TELEGRAM COMMANDS =================

@master_bot.on(events.NewMessage(pattern=r'(?i)^/(login|weblogin|open)'))
async def cmd_weblogin(event):
    uid = event.sender_id
    buttons = [[Button.url("🌐 Open Dashboard", f"{WEBSITE_URL}?uid={uid}")]]
    
    if event.is_private:
        # If they are already in DMs, just send it normally
        await event.reply("⎔ **Safari Fleet Manager**\nClick below to securely login or open your dashboard.", buttons=buttons)
    else:
        # If they are in a group, send it to their DMs for security
        try:
            await master_bot.send_message(uid, "⎔ **Safari Fleet Manager**\nClick below to securely login or open your dashboard.", buttons=buttons)
            
            # Get the bot's username dynamically to create a direct DM link
            me = await master_bot.get_me()
            dm_button = [[Button.url("📬 Go to DMs", f"https://t.me/{me.username}")]]
            
            await event.reply("📩 **Secure Link Sent!**\nI have sent your personal dashboard link to your DMs to keep it safe from others.", buttons=dm_button)
        except Exception:
            # This happens if the user has never started the bot in DMs before
            await event.reply("❌ **I couldn't DM you!**\nPlease start a private chat with me first by clicking my profile, or send the command in my DMs.")



@master_bot.on(events.NewMessage(pattern=r'(?i)^/help'))
async def cmd_help(event):
    msg = (
        "⎔ **Safari Fleet Manager**\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "» /open - Open your Web Dashboard\n"
        "» /login - Link your account\n"
        "» /safari - Start the fleet queue\n"
        "» /exit - Stop the fleet queue\n"
        "» /myfleet - View your Fleet members\n"
        "» /myschedule <on/off/status> - Fleet schedule\n"
        "» /myschedule_time <HH:MM AM/PM> - Set time\n"
        "» /list - View Catch List\n"
        "» /push <name1, name2> - Add to list\n"
        "» /revoke <name1, name2> - Remove from list\n"
        "» /gc - Set notification group\n"
        "» /alert - Toggle Group Broadcasts\n"
        "» /logout - Unlink account\n"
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

@master_bot.on(events.NewMessage(pattern=r'(?i)^/myfleet'))
async def cmd_myfleet(event):
    uid = event.sender_id
    cursor = db.cursor()
    
    # Check if user is an Alt account
    cursor.execute("SELECT main_id FROM alts WHERE alt_id = ? AND status = 'approved'", (uid,))
    res = cursor.fetchone()
    
    if res:
        main_id = res[0]
        main_name = user_configs.get(main_id, {}).get('account_name', f"User {main_id}")
        return await event.reply(f"⎔ **Your Fleet**\n━━━━━━━━━━━━━━━━━━\n» **Role:** Alt Account\n» **Fleet Master:** {main_name} (`{main_id}`)\n\n*Use your Web Dashboard to leave this fleet.*")
    
    # Check if user is a Main account
    cursor.execute("SELECT alt_id FROM alts WHERE main_id = ? AND status = 'approved'", (uid,))
    alts = cursor.fetchall()
    
    if not alts: 
        return await event.reply("⎔ **Your Fleet**\n━━━━━━━━━━━━━━━━━━\n» You have no linked Alt accounts.\nUse your Web Dashboard to invite accounts.")
        
    msg = "⎔ **Your Fleet (Main Account)**\n━━━━━━━━━━━━━━━━━━\n"
    for alt in alts:
        alt_id = alt[0]
        alt_name = user_configs.get(alt_id, {}).get('account_name', f"User {alt_id}")
        msg += f"» 👤 {alt_name} (`{alt_id}`)\n"
        
    msg += "\n*Use your Web Dashboard to manage or kick members.*"
    await event.reply(msg)

@master_bot.on(events.NewMessage(pattern=r'(?i)^/list'))
async def view_list(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("Login first.")
        
    current_list = user_configs[uid]['list']
    formatted_list = "\n".join([f"• {p}" for p in current_list]) if current_list else "Empty"
    buttons = None
    
    if get_main_for_alt(uid) == uid and len(get_fleet_members(uid)) > 1:
        buttons = [[Button.inline("Apply to all fleet members", data=b"apply_list_fleet")]]
        
    await event.reply(f"≡ **Catch List:**\n{formatted_list}", buttons=buttons)

@master_bot.on(events.CallbackQuery(pattern=b"apply_list_fleet"))
async def apply_list_fleet(event):
    uid = event.sender_id
    if get_main_for_alt(uid) != uid: 
        return await event.answer("Only Main accounts can do this.", alert=True)
        
    my_list = user_configs[uid]['list']
    fleet = get_fleet_members(uid)
    
    for mem in fleet:
        if mem != uid and mem in user_configs:
            user_configs[mem]['list'] = my_list.copy()
            update_db_list(mem, my_list)
            
    await event.answer("Catch list applied to all fleet members!", alert=True)

@master_bot.on(events.NewMessage(pattern=r'(?i)^/push'))
async def add_list(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            items = [x.strip() for x in event.text.split(maxsplit=1)[1].split(',') if x.strip()]
            added = []
            for item in items:
                if item.lower() not in [x.lower() for x in user_configs[uid]['list']]:
                    user_configs[uid]['list'].append(item)
                    added.append(item)
            if added: 
                update_db_list(uid, user_configs[uid]['list'])
                await event.reply(f"[+] Added: {', '.join(added)}")
        except: 
            pass

@master_bot.on(events.NewMessage(pattern=r'(?i)^/revoke'))
async def remove_list(event):
    uid = event.sender_id
    if uid in user_configs:
        try:
            items = [x.strip().lower() for x in event.text.split(maxsplit=1)[1].split(',') if x.strip()]
            user_configs[uid]['list'] = [x for x in user_configs[uid]['list'] if x.lower() not in items]
            update_db_list(uid, user_configs[uid]['list'])
            await event.reply("[DEL] Revoked items.")
        except: 
            pass

@master_bot.on(events.NewMessage(pattern=r'(?i)^/gc'))
async def cmd_gc(event):
    if event.is_private: 
        return await event.reply("(!) Use inside Group.")
        
    uid = event.sender_id
    main_id = get_main_for_alt(uid)
    gid = event.chat_id
    
    if uid == main_id:
        fleet = get_fleet_members(uid)
        cursor = db.cursor()
        for mem in fleet:
            if mem in user_configs:
                cursor.execute("UPDATE users SET group_id = ? WHERE user_id = ?", (gid, mem))
                user_configs[mem]['group_id'] = gid
        db.commit()
        await event.reply(f"[+] **Group Linked!**\nNotifications for your entire fleet set here.")
    else: 
        await event.reply("(!) Only Main accounts can set the fleet group.")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/alert'))
async def cmd_alert(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("(!) Please /login first.")
        
    main_id = get_main_for_alt(uid)
    if uid != main_id: 
        return await event.reply("(!) Only Main accounts can toggle fleet alerts.")
        
    current_status = user_configs[uid]['notification_status']
    status_text = "DM + Group [!]" if current_status == 1 else "DM Only [x]"
    btn_text = "Switch to DM Only" if current_status == 1 else "Switch to DM + Group"
    
    msg = (f"⎔ **Fleet Notification Settings**\n━━━━━━━━━━━━━━━━━━\n» **Current Mode:** {status_text}\nUse the button below to toggle broadcasts for the whole fleet.")
    await event.reply(msg, buttons=[Button.inline(btn_text, b"toggle_alert_btn")])

@master_bot.on(events.CallbackQuery(pattern=b"toggle_alert_btn"))
async def alert_toggle_handler(event):
    uid = event.sender_id
    main_id = get_main_for_alt(uid)
    
    if uid != main_id: 
        return await event.answer("Not authorized.", alert=True)
        
    curr = user_configs[uid]['notification_status']
    new_status = 1 if curr == 0 else 0
    
    fleet = get_fleet_members(uid)
    cursor = db.cursor()
    for mem in fleet:
        if mem in user_configs:
            cursor.execute("UPDATE users SET notification_status = ? WHERE user_id = ?", (new_status, mem))
            user_configs[mem]['notification_status'] = new_status
    db.commit()
    
    status_text = "DM + Group [!]" if new_status == 1 else "DM Only [x]"
    btn_text = "Switch to DM Only" if new_status == 1 else "Switch to DM + Group"
    msg = (f"⎔ **Fleet Notification Settings**\n━━━━━━━━━━━━━━━━━━\n» **Current Mode:** {status_text}\nUse the button below to toggle broadcasts for the whole fleet.")
    
    await event.edit(msg, buttons=[Button.inline(btn_text, b"toggle_alert_btn")])
    await event.answer(f"Fleet alerts set to: {'DM + Group' if new_status == 1 else 'DM Only'}")

@master_bot.on(events.CallbackQuery(pattern=b"inv_(acc|rej)_(\d+)"))
async def handle_invite_response(event):
    alt_uid = event.sender_id
    action = event.pattern_match.group(1).decode('utf-8')
    main_uid = int(event.pattern_match.group(2).decode('utf-8'))
    
    cursor = db.cursor()
    cursor.execute("SELECT * FROM alts WHERE main_id = ? AND alt_id = ? AND status = 'pending'", (main_uid, alt_uid))
    
    if not cursor.fetchone(): 
        return await event.answer("(!) Invite expired or already answered.", alert=True)
        
    alt_name = user_configs.get(alt_uid, {}).get('account_name', f"User {alt_uid}")
    
    if action == "acc":
        cursor.execute("UPDATE alts SET status = 'approved' WHERE main_id = ? AND alt_id = ?", (main_uid, alt_uid))
        db.commit()
        await event.edit("✅ **Account Linked!**\nYou are now part of their Fleet Queue.")
        try: 
            await master_bot.send_message(main_uid, f"✅ **{alt_name}** accepted your fleet invite!")
        except: 
            pass
    else:
        cursor.execute("DELETE FROM alts WHERE main_id = ? AND alt_id = ?", (main_uid, alt_uid))
        db.commit()
        await event.edit("❌ **Invite Rejected.**")
        try: 
            await master_bot.send_message(main_uid, f"❌ **{alt_name}** rejected your fleet invite.")
        except: 
            pass

@master_bot.on(events.NewMessage(pattern=r'(?i)^/safari'))
async def cmd_safari(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("(!) Please /login first.")
        
    main_id = get_main_for_alt(uid)
    fleet_status[main_id] = True
    await advance_queue(main_id)
    await event.reply("■ **Fleet Queue Started!**")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/exit'))
async def cmd_exit(event):
    uid = event.sender_id
    main_id = get_main_for_alt(uid)
    fleet_status[main_id] = False
    for mem in get_fleet_members(main_id):
        if mem in user_configs: 
            user_configs[mem]['hunting'] = False
            user_configs[mem]['mode'] = 'STOPPED'
    await event.reply("□ **Fleet Stopped.**")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/myschedule (on|off|status)'))
async def cmd_myschedule_toggle(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("(!) Please /login first.")
    if get_main_for_alt(uid) != uid: 
        return await event.reply("(!) Only Main accounts can manage the fleet schedule.")
        
    arg = event.pattern_match.group(1).lower()
    if arg == 'status':
        is_active = user_configs[uid].get('schedule_active', False)
        time_str = user_configs[uid].get('schedule_time', '10:00 AM')
        return await event.reply(f"⎔ **Your Fleet Schedule**\n━━━━━━━━━━━━━━━━━━\n» **Status:** {'[ON]' if is_active else '[OFF]'}\n» **Start Time:** `{time_str}` (IST)")
        
    is_on = 1 if arg == 'on' else 0
    db.cursor().execute("UPDATE users SET schedule_active = ? WHERE user_id = ?", (is_on, uid))
    db.commit()
    user_configs[uid]['schedule_active'] = bool(is_on)
    await event.reply(f"[+] Your fleet schedule turned **{arg.upper()}**.")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/myschedule_time (.+)'))
async def cmd_myschedule_time(event):
    uid = event.sender_id
    if uid not in user_configs: 
        return await event.reply("(!) Please /login first.")
    if get_main_for_alt(uid) != uid: 
        return await event.reply("(!) Only Main accounts can manage the fleet schedule.")
        
    time_str = event.pattern_match.group(1).strip().upper()
    try:
        datetime.strptime(time_str, "%I:%M %p")
        db.cursor().execute("UPDATE users SET schedule_time = ? WHERE user_id = ?", (time_str, uid))
        db.commit()
        user_configs[uid]['schedule_time'] = time_str
        await event.reply(f"[+] Your fleet start time set to: `{time_str}` (IST).")
    except ValueError: 
        await event.reply("(!) Invalid Format. Use `HH:MM AM/PM` (e.g., `10:00 AM`)")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/logout'))
async def cmd_logout(event):
    uid = event.sender_id
    if uid in user_tasks: 
        user_tasks[uid].cancel()
    if uid in user_clients:
        try: 
            await user_clients[uid].disconnect()
        except: 
            pass
            
    db.cursor().execute("DELETE FROM users WHERE user_id = ?", (uid,))
    db.commit()
    if uid in user_configs: 
        del user_configs[uid]
        
    await event.reply("[-] **Logged out.**")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/stats'))
async def cmd_global_stats(event):
    if event.sender_id != OWNER_ID: return
    msg = (f"≡ **Global Stats**\n━━━━━━━━━━━━━━━━━━\n» **Total Users:** {len(user_configs)}\n» **Active Hunters:** {sum(1 for u in user_configs.values() if u['hunting'])}\n» **Total Catches:** {sum(u['stats']['total_caught'] for u in user_configs.values())}")
    await event.reply(msg)

@master_bot.on(events.NewMessage(pattern=r'(?i)^/log'))
async def cmd_log(event):
    if event.sender_id != OWNER_ID: return
    log_preview = "(!) No log file found."
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r') as f: 
                log_preview = "".join(f.readlines()[-15:])
        except: 
            log_preview = "Error reading log."
            
    buttons = [
        [Button.inline("[Refresh]", b"refresh_log")], 
        [Button.inline("[DL] Full Log", b"dl_log")], 
        [Button.inline("[🗑 Delete Log]", b"del_log")]
    ]
    await event.reply(f"**System Log**:\n```log\n{log_preview}\n```", buttons=buttons)

@master_bot.on(events.CallbackQuery(data=b"refresh_log"))
async def refresh_log_handler(event):
    if event.sender_id != OWNER_ID: return
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE, 'r') as f: 
                log_preview = "".join(f.readlines()[-15:])
            buttons = [
                [Button.inline("[Refresh]", b"refresh_log")], 
                [Button.inline("[DL] Full Log", b"dl_log")], 
                [Button.inline("[🗑 Delete Log]", b"del_log")]
            ]
            await event.edit(f"**System Log**:\n```log\n{log_preview}\n```", buttons=buttons)
        except MessageNotModifiedError: 
            await event.answer("Log is up to date.")

@master_bot.on(events.CallbackQuery(data=b"dl_log"))
async def download_log_handler(event):
    if event.sender_id != OWNER_ID: return
    if os.path.exists(LOG_FILE): 
        await event.client.send_file(event.chat_id, LOG_FILE, caption="[FILE] **System Log**")
    else: 
        await event.answer("(!) Log file not found!", alert=True)

@master_bot.on(events.CallbackQuery(data=b"del_log"))
async def delete_log_handler(event):
    if event.sender_id != OWNER_ID: return
    if os.path.exists(LOG_FILE): 
        open(LOG_FILE, 'w').close()
        await event.answer("Log file cleared!")
        buttons = [
            [Button.inline("[Refresh]", b"refresh_log")], 
            [Button.inline("[DL] Full Log", b"dl_log")], 
            [Button.inline("[🗑 Delete Log]", b"del_log")]
        ]
        await event.edit("**System Log**:\n```log\nLog cleared.\n```", buttons=buttons)
    else: 
        await event.answer("No log file to delete.", alert=True)

@master_bot.on(events.NewMessage(pattern=r'(?i)^/allsafari'))
async def cmd_allsafari(event):
    if event.sender_id != OWNER_ID: return
    count = 0
    for uid in user_configs:
        if uid == get_main_for_alt(uid): 
            fleet_status[uid] = True
            asyncio.create_task(advance_queue(uid))
            count += 1
    await event.reply(f">>> **Force Started** queues for {count} main accounts.")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/allexit'))
async def cmd_allexit(event):
    if event.sender_id != OWNER_ID: return
    for uid in user_configs.keys():
        fleet_status[uid] = False
        if uid in user_configs: 
            user_configs[uid]['hunting'] = False
            user_configs[uid]['mode'] = 'STOPPED'
    await event.reply(f"[STOP] **Force Stopped** all bots and queues.")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/fullexport'))
async def cmd_fullexport(event):
    if event.sender_id != OWNER_ID: return
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    users_data = [dict(zip([d[0] for d in cursor.description], row)) for row in cursor.fetchall()]
    
    cursor.execute("SELECT * FROM alts")
    alts_data = [dict(zip([d[0] for d in cursor.description], row)) for row in cursor.fetchall()]
    
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file: 
        zip_file.writestr("hexabot_data.json", json.dumps({"users": users_data, "alts": alts_data}, indent=4))
        
    zip_buffer.seek(0)
    zip_buffer.name = f"hexabot_backup_{datetime.now().strftime('%Y%m%d')}.zip"
    await event.reply("[SAVE] **Full Database Backup (ZIP):**", file=zip_buffer)

@master_bot.on(events.NewMessage(pattern=r'(?i)^/fullimport'))
async def cmd_fullimport(event):
    if event.sender_id != OWNER_ID: return
    if not event.is_reply: return await event.reply("(!) Reply to a ZIP file.")
    
    reply = await event.get_reply_message()
    if not reply.document: return await event.reply("(!) No file found.")
    
    status_msg = await event.reply("⏳ **Importing...**\nStopping active bots first...")
    try:
        if user_tasks:
            for task in list(user_tasks.values()): task.cancel()
            user_tasks.clear()
        if user_clients:
            for client in list(user_clients.values()):
                try: await client.disconnect()
                except: pass
            user_clients.clear()
            user_configs.clear()

        file_bytes = await reply.download_media(bytes)
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
            with z.open("hexabot_data.json") as f: data = json.load(f)
        
        cursor = db.cursor()
        users_list = data.get("users", []) if isinstance(data, dict) else data
        alts_list = data.get("alts", []) if isinstance(data, dict) else []
        
        count = connected_count = 0
        for u in users_list:
            cursor.execute("""INSERT OR REPLACE INTO users (user_id, session, poke_list, ball, total_matched, total_caught, total_fled, total_shiny, daily_limit_reached, start_time, notification_status, group_id, schedule_active, schedule_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", 
                           (u['user_id'], u['session'], u['poke_list'], u['ball'], u['total_matched'], u['total_caught'], u['total_fled'], u.get('total_shiny', 0), u.get('daily_limit_reached', 0), u['start_time'], u['notification_status'], u['group_id'], u.get('schedule_active', 0), u.get('schedule_time', '10:00 AM')))
            try: 
                current_list = json.loads(u['poke_list'])
            except: 
                current_list = DEFAULT_LIST
                
            user_configs[u['user_id']] = {'list': current_list, 'ball': u['ball'], 'hunting': False, 'mode': 'STOPPED', 'limit_reached': bool(u.get('daily_limit_reached', 0)), 'schedule_active': bool(u.get('schedule_active', 0)), 'schedule_time': u.get('schedule_time', '10:00 AM'), 'stats': {'total_caught': u['total_caught'], 'total_fled': u['total_fled'], 'total_matched': u['total_matched'], 'total_shiny': u.get('total_shiny', 0)}, 'notification_status': u['notification_status'], 'group_id': u['group_id'], 'account_name': f"User {u['user_id']}"}
            user_tasks[u['user_id']] = asyncio.create_task(run_userbot(u['user_id'], u['session']))
            
            connected_count += 1
            count += 1
            if connected_count % 3 == 0: 
                await asyncio.sleep(2)
            
        cursor.execute("DELETE FROM alts")
        for a in alts_list: 
            cursor.execute("INSERT INTO alts (main_id, alt_id, status) VALUES (?, ?, ?)", (a['main_id'], a['alt_id'], a['status']))
        db.commit()
        
        await status_msg.edit(f"[RESTORE] **Success!**\n\n» **Restored:** {count} users\n» **Active:** {connected_count} bots running")
    except Exception as e: 
        await status_msg.edit(f"[ERR] Import Failed: {str(e)}")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/schedule (on|off|status)'))
async def cmd_schedule_toggle(event):
    if event.sender_id != OWNER_ID: return
    arg = event.pattern_match.group(1).lower()
    if arg == 'status': 
        return await event.reply(f"[TIME] **Global Scheduler Status**\n━━━━━━━━━━━━━━━━━━\n» **Current Time:** `{datetime.now(IST).strftime('%I:%M %p')}`\n» **Status:** {'[ON] Active' if scheduler_settings['active'] else '[OFF] Inactive'}\n» **Start Time:** `{scheduler_settings['start_time']}`")
        
    is_on = (arg == 'on')
    set_setting('scheduler_active', str(is_on))
    scheduler_settings['active'] = is_on
    await event.reply(f"[TIME] Global Scheduler turned **{arg.upper()}**.")

@master_bot.on(events.NewMessage(pattern=r'(?i)^/schedule_start (.+)'))
async def cmd_sched_start(event):
    if event.sender_id != OWNER_ID: return
    time_str = event.pattern_match.group(1).strip().upper()
    try:
        datetime.strptime(time_str, "%I:%M %p")
        set_setting('scheduler_time', time_str)
        scheduler_settings['start_time'] = time_str
        await event.reply(f"[TIME] Global Start time set to: `{time_str}` (IST).")
    except ValueError: 
        await event.reply("(!) Invalid Format.")

# --- ROBUST SCHEDULER TASK ---
async def scheduler_loop():
    last_minute = None
    while True:
        now_ist = datetime.now(IST)
        time_str = now_ist.strftime("%I:%M %p") 
        current_minute = now_ist.strftime("%Y-%m-%d %H:%M")
        
        if current_minute != last_minute:
            last_minute = current_minute
            triggered_mains = set()

            if now_ist.hour == 5 and now_ist.minute == 0:
                reset_daily_stats()

            if scheduler_settings['active'] and time_str == scheduler_settings['start_time']:
                for uid in user_configs:
                    if uid == get_main_for_alt(uid): 
                        fleet_status[uid] = True
                        asyncio.create_task(advance_queue(uid))
                        triggered_mains.add(uid)

            for uid, config in user_configs.items():
                if uid == get_main_for_alt(uid) and uid not in triggered_mains:
                    if config.get('schedule_active') and time_str == config.get('schedule_time'):
                        fleet_status[uid] = True
                        asyncio.create_task(advance_queue(uid))
                        
        await asyncio.sleep(10)

# --- MAIN ---
async def main():
    scheduler_settings['active'] = (get_setting('scheduler_active', 'False') == 'True')
    scheduler_settings['start_time'] = get_setting('scheduler_time', '10:00 AM')
    
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users")
    cols = [d[0] for d in cursor.description]
    for row in cursor.fetchall():
        data = dict(zip(cols, row))
        uid = data['user_id']
        try: 
            current_list = json.loads(data['poke_list'])
        except: 
            current_list = DEFAULT_LIST
        
        user_configs[uid] = {
            'list': current_list, 'ball': data['ball'], 'hunting': False, 'mode': 'STOPPED', 
            'limit_reached': bool(data.get('daily_limit_reached', 0)), 
            'schedule_active': bool(data.get('schedule_active', 0)),
            'schedule_time': data.get('schedule_time', '10:00 AM'),
            'stats': {'total_caught': data['total_caught'], 'total_fled': data['total_fled'], 'total_matched': data['total_matched'], 'total_shiny': data.get('total_shiny', 0)}, 
            'notification_status': data['notification_status'], 'group_id': data['group_id'],
            'account_name': f"User {uid}"
        }
        user_tasks[uid] = asyncio.create_task(run_userbot(uid, data['session']))
    
    asyncio.create_task(scheduler_loop())
    asyncio.create_task(start_web_server()) 
    logger.info("Fleet Manager started.")
    await master_bot.run_until_disconnected()

if __name__ == '__main__':
    master_bot.loop.run_until_complete(main())
