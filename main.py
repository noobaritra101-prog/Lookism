import telebot
import random
import time
import os
import sys
import subprocess
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# Import our modular files
import config
import database
import engine       # Handles PvE (Wild Hunt) Rendering & Utils
import pvp_manager  # Handles PvP (Multiplayer) Logic & Rendering

# Initialize Bot
bot = telebot.TeleBot(config.BOT_TOKEN)

# ==========================================
# 🛡️ SYSTEM & ADMIN COMMANDS
# ==========================================

@bot.message_handler(commands=['update'])
def update_bot(message):
    if message.from_user.id != config.OWNER_ID: return
    msg = bot.send_message(message.chat.id, "🔄 **Updating...**", parse_mode="Markdown")
    try:
        output = subprocess.check_output(["git", "pull"], stderr=subprocess.STDOUT)
        result = output.decode("utf-8")
        if "Already up to date" in result:
            bot.edit_message_text(f"✅ **System Up-to-Date**\n`{result}`", message.chat.id, msg.message_id, parse_mode="Markdown")
        else:
            bot.edit_message_text(f"⬇️ **Update Pulled!**\n`{result}`\n\n🔄 Restarting...", message.chat.id, msg.message_id, parse_mode="Markdown")
            os.execl(sys.executable, sys.executable, *sys.argv)
    except Exception as e:
        bot.edit_message_text(f"❌ Error: `{str(e)}`", message.chat.id, msg.message_id, parse_mode="Markdown")

@bot.message_handler(commands=['restart'])
def restart_bot(message):
    if message.from_user.id != config.OWNER_ID: return
    bot.reply_to(message, "🔄 **Restarting system...**", parse_mode="Markdown")
    os.execl(sys.executable, sys.executable, *sys.argv)

@bot.message_handler(commands=['addsudo'])
def add_sudo_user(message):
    if message.from_user.id != config.OWNER_ID: return
    if not message.reply_to_message:
        bot.reply_to(message, "⚠️ Reply to a user to add them as Admin.")
        return
    new_sudo = message.reply_to_message.from_user.id
    database.add_sudo(new_sudo)
    bot.reply_to(message, f"✅ User `{new_sudo}` is now an Admin.", parse_mode="Markdown")

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    if not database.is_sudo(message.from_user.id): return
    
    if "on" in message.text.lower():
        database.max_all_users()
        bot.reply_to(message, "🌍 **GLOBAL BETA ACTIVATED**\nAll users have max resources!", parse_mode="Markdown")
    else:
        data = database.get_user(message.from_user.id)
        data['gold'] = 999999999
        for k in config.ORBS: data['inventory'][k] = 999
        bot.reply_to(message, "🛠 **BETA MODE**: Your resources maxed.", parse_mode="Markdown")

# ==========================================
# ⚔️ PVP COMMAND (Multiplayer)
# ==========================================

@bot.message_handler(commands=['fight'])
def pvp_fight_command(message):
    # Route logic to pvp_manager.py
    pvp_manager.handle_fight_command(message, bot)

# ==========================================
# 🌿 PVE COMMAND (Wild Hunt)
# ==========================================

@bot.message_handler(commands=['hunt'])
def start_hunt(message):
    # 1. Check DM
    if message.chat.type != "private":
        bot_username = bot.get_me().username
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("👉 Click to Hunt", url=f"https://t.me/{bot_username}?start=hunt"))
        bot.reply_to(message, "❌ **Hunting is allowed in DMs only!**", reply_markup=markup)
        return

    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    # 2. Check Party
    if not user_data['party']:
        bot.reply_to(message, "⚠️ You have no active party! Use /start to pick a starter.")
        return

    # 3. Auto-Heal Leader if dead (Gameplay QoL)
    active_pet = user_data['party'][0]
    if active_pet['curr_hp'] <= 0: active_pet['curr_hp'] = active_pet['max_hp']

    # 4. Generate & Save Battle
    enemy = engine.generate_wild_monster()
    
    battle_data = {
        "mode": "pve", # FLAG: This is a Wild Battle
        "enemy": enemy,
        "player": active_pet,
        "p1_name": message.from_user.first_name,
        "p1_pet": active_pet, # Alias for render compatibility
        "logs": ["Encounter started!", "What will you do?"],
        "active": True
    }
    database.create_battle(user_id, battle_data)
    
    text = (
        f"⚠️ **Wild {enemy['name']} appeared!**\n"
        f"Rarity: {enemy['rarity']} | Lv.{enemy['level']}\n\n"
        "Do you want to tame it?"
    )
    bot.send_message(message.chat.id, text, reply_markup=engine.get_encounter_markup(), parse_mode="Markdown")

# ==========================================
# 🎮 STANDARD GAME COMMANDS
# ==========================================

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    # If starting from a deep link (e.g. /start hunt)
    if len(message.text.split()) > 1 and message.text.split()[1] == "hunt":
        start_hunt(message)
        return

    if user_data['party']:
        bot.send_message(message.chat.id, f"👋 **Welcome back, {message.from_user.first_name}!**\nYour party is ready.", parse_mode="Markdown")
        return

    text = f"👋 **Welcome, {message.from_user.first_name}!**\nChoose your first partner:"
    markup = InlineKeyboardMarkup()
    for key, data in config.STARTERS.items():
        markup.add(InlineKeyboardButton(data['name'], callback_data=f"start_{key}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['shop'])
def open_shop(message):
    user_data = database.get_user(message.from_user.id)
    text = f"🛒 **SHOP**\nGold: {user_data['gold']} G\n\nTap to buy:"
    markup = InlineKeyboardMarkup()
    for k, v in config.ORBS.items():
        markup.add(InlineKeyboardButton(f"{v['name']} - {v['price']}G", callback_data=f"buy_{k}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['bag'])
def open_bag(message):
    user_data = database.get_user(message.from_user.id)
    text = "🎒 **INVENTORY**\n"
    for k, v in user_data.get('inventory', {}).items():
        if v > 0:
            name = config.ORBS.get(k, {'name': k})['name']
            text += f"▪️ {name}: x{v}\n"
    text += f"\n💰 Gold: {user_data['gold']}"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# --- Helper Function (Safe Mode - No Markdown) ---
def render_party_dashboard(user_data):
    party = user_data.get('party', [])
    text = "👥 ACTIVE PARTY\n\n"  # Removed ** bolding
    markup = InlineKeyboardMarkup()
    
    if not party:
        text += "(Your party is empty)\n"
    else:
        for i, p in enumerate(party):
            # Simple text format to prevent crashes
            text += f"{i+1}. {p['name']} (Lv.{p['level']}) - {int(p['curr_hp'])}/{int(p['max_hp'])} HP\n"
            markup.add(InlineKeyboardButton(f"❌ Remove: {p['name']}", callback_data=f"party_remove_{i}"))
    
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
        
    return text, markup

# --- Handler ---
@bot.callback_query_handler(func=lambda call: call.data.startswith('party_'))
def handle_party_callbacks(call):
    print(f"DEBUG: Button clicked: {call.data}") # Debug 1
    
    try:
        user_id = call.from_user.id
        user_data = database.get_user(user_id)
        
        # --- REMOVE LOGIC ---
        if "remove" in call.data:
            index = int(call.data.split('_')[2])
            
            if index < len(user_data['party']):
                removed_char = user_data['party'].pop(index)
                user_data['storage'].append(removed_char)
                database.save_user(user_id, user_data)
                print("DEBUG: Database saved successfully") # Debug 2
                
                # 1. Update the Dashboard FIRST (Critical Step)
                text, markup = render_party_dashboard(user_data)
                
                # We remove parse_mode here to prevent formatting crashes
                bot.edit_message_text(
                    chat_id=call.message.chat.id, 
                    message_id=call.message.message_id, 
                    text=text, 
                    reply_markup=markup
                )
                print("DEBUG: Dashboard updated") # Debug 3
                
                # 2. Then send the notification
                bot.answer_callback_query(call.id, text=f"{removed_char['name']} removed!")

        # --- ADD MENU LOGIC ---
        elif call.data == "party_add_menu":
            text = "📦 STORAGE (Select to Add)\n\n"
            markup = InlineKeyboardMarkup()
            
            for i, char in enumerate(user_data['storage']):
                markup.add(InlineKeyboardButton(f"📥 {char['name']}", callback_data=f"party_select_{i}"))
            
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="party_back"))
            
            bot.edit_message_text(
                chat_id=call.message.chat.id, 
                message_id=call.message.message_id, 
                text=text, 
                reply_markup=markup
            )

        # --- CONFIRM ADD LOGIC ---
        elif "select" in call.data:
            index = int(call.data.split('_')[2])
            
            if len(user_data['party']) < 3:
                added_char = user_data['storage'].pop(index)
                user_data['party'].append(added_char)
                database.save_user(user_id, user_data)
                
                text, markup = render_party_dashboard(user_data)
                bot.edit_message_text(
                    chat_id=call.message.chat.id, 
                    message_id=call.message.message_id, 
                    text=text, 
                    reply_markup=markup
                )
                bot.answer_callback_query(call.id, text=f"{added_char['name']} added!")

        # --- BACK LOGIC ---
        elif call.data == "party_back":
            text, markup = render_party_dashboard(user_data)
            bot.edit_message_text(
                chat_id=call.message.chat.id, 
                message_id=call.message.message_id, 
                text=text, 
                reply_markup=markup
            )

    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        # This will verify if your code is crashing
        bot.answer_callback_query(call.id, text="⚠️ Error occurred!")
           
@bot.message_handler(commands=['mybeast'])
def show_beasts(message):
    user_data = database.get_user(message.from_user.id)
    box = user_data['box']
    
    if not box:
        bot.reply_to(message, "📦 **Storage is empty.**\nUse /hunt to catch monsters!")
        return

    text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
    # Formatting the list beautifully
    for i, p in enumerate(box):
        # Example: 1. Fire Slime [Rare] (Lv. 5)
        text += f"▪️ {i+1}. **{p['name']}** [{p['rarity']}] - Lv.{p['level']}\n"
        
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# ==========================================
# ⚡ THE ROUTER (CALLBACK HANDLER)
# ==========================================

@bot.callback_query_handler(func=lambda call: True)
def callback_router(call):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # --- ROUTE 1: PVP ACTIONS ---
    # These callback headers must match what is in pvp_manager.py
    if action.startswith("pvp_"):
        if "accept" in action:
            pvp_manager.start_battle(call, bot)
        elif "switch_menu" in action:
            battle = database.get_battle(user_id)
            if battle: pvp_manager.handle_switch_menu(call, bot, battle)
        elif "doswap_" in action:
            battle = database.get_battle(user_id)
            if battle: pvp_manager.handle_swap(call, bot, battle)
        elif "back" in action:
            battle = database.get_battle(user_id)
            if battle: pvp_manager.handle_back_to_fight(call, bot, battle)
        elif "surrender" in action:
            battle = database.get_battle(user_id)
            if battle: pvp_manager.handle_surrender(call, bot, battle)
        return

    # --- ROUTE 2: BATTLE (PvP or PvE) ---
    battle = database.get_battle(user_id)
    
    if battle and battle['active']:
        
        # A. ATTACKS (Shared trigger 'atk_')
        if action.startswith("atk_"):
            if battle.get('mode') == 'pvp':
                # Send to PvP Manager
                pvp_manager.handle_turn(call, bot, battle)
            else:
                # Handle PvE Locally (Function defined below)
                handle_pve_turn(call, battle, user_data, action)
            return

        # B. PVE SPECIFIC ACTIONS (Bag, Switch, Run)
        # These buttons only exist in PvE mode
        if battle.get('mode') == 'pve':
            if action == "act_bag":
                markup = InlineKeyboardMarkup()
                for k, v in user_data['inventory'].items():
                    if "orb" in k and v > 0:
                        markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"useorb_{k}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
            
            elif action == "act_switch":
                # PvE Switch Logic (Simple version: swap leader)
                markup = InlineKeyboardMarkup()
                for i, p in enumerate(user_data['party']):
                    if p['curr_hp'] > 0:
                         markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP)", callback_data=f"pveswap_{i}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

            elif action.startswith("pveswap_"):
                idx = int(action.split("_")[1])
                # In PvE structure, 'player' key holds active pet.
                # Ideally, you'd track index, but for simple PvE, we swap dicts
                battle['player'] = user_data['party'][idx]
                battle['logs'].append(f"Switched to {battle['player']['name']}!")
                text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

            elif action == "back_to_fight":
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']))

            elif action == "act_run":
                battle['active'] = False
                database.end_battle(user_id)
                bot.edit_message_text("🏃 You ran away safely.", call.message.chat.id, call.message.message_id)

            elif action.startswith("useorb_"):
                handle_catch_attempt(call, battle, user_data, action)

    # --- ROUTE 3: SYSTEM ACTIONS ---
    if action == "confirm_fight": # Start Wild Battle
        if battle:
            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

    elif action.startswith("start_"):
        if user_data['party']: 
            bot.answer_callback_query(call.id, "Already have a partner!", show_alert=True)
            return
        key = action.replace("start_", "")
        if key in config.STARTERS:
            starter = config.STARTERS[key]
            new_pet = {"name": starter['name'], "element": starter['element'], "rarity": "Common", "level": 5, "max_hp": 100, "curr_hp": 100, "moves": starter['moves']}
            user_data['party'].append(new_pet)
            bot.edit_message_text(f"✅ You chose **{starter['name']}**!\nUse /hunt to start.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

    elif action.startswith("buy_"):
        item = action.replace("buy_", "")
        if item in config.ORBS:
            price = config.ORBS[item]['price']
            if user_data['gold'] >= price:
                user_data['gold'] -= price
                user_data['inventory'][item] = user_data['inventory'].get(item, 0) + 1
                bot.answer_callback_query(call.id, f"Bought {config.ORBS[item]['name']}!")
            else:
                bot.answer_callback_query(call.id, "Not enough gold!", show_alert=True)

    elif action.startswith("party_remove_"):
        idx = int(action.split("_")[2])
        if idx < len(user_data['party']) and len(user_data['party']) > 1:
            removed = user_data['party'].pop(idx)
            removed['curr_hp'] = removed['max_hp']
            user_data['box'].append(removed)
            bot.send_message(call.message.chat.id, f"✅ {removed['name']} moved to Storage.")
            bot.delete_message(call.message.chat.id, call.message.message_id)

    elif action == "party_add_menu":
        if not user_data['box']: 
            bot.answer_callback_query(call.id, "Storage empty!")
            return
        markup = InlineKeyboardMarkup()
        for i, p in enumerate(user_data['box']):
            markup.add(InlineKeyboardButton(f"➕ {p['name']}", callback_data=f"party_do_add_{i}"))
        bot.edit_message_text("Select to add:", call.message.chat.id, call.message.message_id, reply_markup=markup)

    elif action.startswith("party_do_add_"):
        idx = int(action.split("_")[3])
        if len(user_data['party']) < 3 and idx < len(user_data['box']):
            added = user_data['box'].pop(idx)
            user_data['party'].append(added)
            bot.send_message(call.message.chat.id, f"✅ {added['name']} added to party.")
            bot.delete_message(call.message.chat.id, call.message.message_id)

# ==========================================
# 🧠 PVE LOGIC (Local Helper Functions)
# ==========================================

def handle_pve_turn(call, battle, user_data, action):
    # 1. Player Hit
    move_idx = int(action.split("_")[1])
    moves = battle['player'].get('moves', ["Hit"])
    move = moves[move_idx] if move_idx < len(moves) else "Hit"
    
    dmg = random.randint(10, 25)
    battle['enemy']['curr_hp'] -= dmg
    battle['logs'].append(f"Used {move}! -{dmg}")
    
    # Render (Hide buttons)
    temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
    bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

    # Check Win
    if battle['enemy']['curr_hp'] <= 0:
        battle['active'] = False
        user_data['gold'] += 100
        for p in user_data['party']: p['curr_hp'] = p['max_hp'] # Auto-heal
        bot.edit_message_text(f"🏆 **VICTORY!**\nDefeated {battle['enemy']['name']}!\n💰 +100 Gold\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(call.from_user.id)
        return

    # 2. AI Turn
    time.sleep(1.2)
    e_dmg = random.randint(5, 15)
    battle['player']['curr_hp'] -= e_dmg
    battle['logs'].append(f"Enemy attacked! -{e_dmg}")

    if battle['player']['curr_hp'] <= 0:
        battle['active'] = False
        for p in user_data['party']: p['curr_hp'] = p['max_hp'] # Auto-heal
        bot.edit_message_text("💀 **DEFEAT...**\nYour beast fainted.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(call.from_user.id)
        return

    # 3. Show Buttons
    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

def handle_catch_attempt(call, battle, user_data, action):
    orb_key = action.replace("useorb_", "")
    user_id = call.from_user.id
    
    if user_data['inventory'].get(orb_key, 0) > 0:
        user_data['inventory'][orb_key] -= 1
        if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
        
        base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
        orb_pwr = config.ORBS[orb_key]['power']
        chance = (base * orb_pwr) + 20
        
        if random.uniform(0, 100) <= chance:
            battle['active'] = False
            if len(user_data['party']) < 3:
                user_data['party'].append(battle['enemy'])
                dest = "Party"
            else:
                user_data['box'].append(battle['enemy'])
                dest = "Storage"
            
            for p in user_data['party']: p['curr_hp'] = p['max_hp'] # Auto-heal
            bot.edit_message_text(f"✨ **GOTCHA!**\nCaught {battle['enemy']['name']}!\nSent to {dest}.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            database.end_battle(user_id)
        else:
            battle['logs'].append("Orb failed!")
            # Trigger Enemy Turn on failed catch
            e_dmg = random.randint(5, 15)
            battle['player']['curr_hp'] -= e_dmg
            battle['logs'].append(f"Enemy hit! -{e_dmg}")
            
            if battle['player']['curr_hp'] <= 0:
                battle['active'] = False
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                bot.edit_message_text("💀 **DEFEAT...**\nOrb failed & beast fainted.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
    else:
        bot.answer_callback_query(call.id, "No orb left!")

# --- START ---
print("Bot is running...")
bot.infinity_polling()
