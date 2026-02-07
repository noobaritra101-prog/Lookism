import telebot
import random
import time
import os
import sys
import subprocess
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# Import our modules
import config
import database
import engine

# Initialize Bot
bot = telebot.TeleBot(config.BOT_TOKEN)

# ==========================================
# 🛡️ ADMIN & SYSTEM COMMANDS
# ==========================================

@bot.message_handler(commands=['addsudo'])
def add_sudo_user(message):
    if message.from_user.id != config.OWNER_ID: return
    
    if not message.reply_to_message:
        bot.reply_to(message, "⚠️ Reply to a user to add them as Sudo.")
        return
        
    new_sudo = message.reply_to_message.from_user.id
    database.add_sudo(new_sudo)
    bot.reply_to(message, f"✅ User `{new_sudo}` is now an Admin.", parse_mode="Markdown")

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    # Check if user is Owner or Sudo
    if not database.is_sudo(message.from_user.id): return

    # Check if "on" is passed (Global Max)
    if "on" in message.text.lower():
        database.max_all_users()
        bot.reply_to(message, "🌍 **GLOBAL BETA ACTIVATED**\nAll registered users now have max resources!", parse_mode="Markdown")
    else:
        # Local max for the caller
        data = database.get_user(message.from_user.id)
        data['gold'] = 999999999
        for k in config.ORBS: data['inventory'][k] = 999
        bot.reply_to(message, "🛠 **BETA MODE**: Your resources maxed.", parse_mode="Markdown")

@bot.message_handler(commands=['update'])
def update_bot(message):
    if message.from_user.id != config.OWNER_ID: return
    msg = bot.send_message(message.chat.id, "🔄 **Updating...**", parse_mode="Markdown")
    try:
        output = subprocess.check_output(["git", "pull"], stderr=subprocess.STDOUT)
        result = output.decode("utf-8")
        bot.edit_message_text(f"⬇️ **Result:**\n`{result}`\n\n🔄 Restarting...", message.chat.id, msg.message_id, parse_mode="Markdown")
        os.execl(sys.executable, sys.executable, *sys.argv)
    except Exception as e:
        bot.edit_message_text(f"❌ Error: `{str(e)}`", message.chat.id, msg.message_id, parse_mode="Markdown")

# ==========================================
# ⚔️ PVP SYSTEM (User vs User)
# ==========================================

@bot.message_handler(commands=['fight'])
def challenge_user(message):
    if not message.reply_to_message:
        bot.reply_to(message, "⚠️ **PvP Error**: Reply to a user to fight them!")
        return

    p1 = message.from_user
    p2 = message.reply_to_message.from_user

    if p2.bot:
        bot.reply_to(message, "🤖 You can't fight bots (use /hunt)!")
        return
    if p1.id == p2.id:
        bot.reply_to(message, "🤡 You can't fight yourself.")
        return

    # Check if both have active parties
    db1 = database.get_user(p1.id)
    db2 = database.get_user(p2.id)

    if not db1['party'] or not db2['party']:
        bot.reply_to(message, "⚠️ Both players need a Party! Use /start or /myparty.")
        return

    # Send Challenge Button
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("✅ Accept Battle", callback_data=f"pvp_accept_{p1.id}_{p2.id}"))
    
    bot.send_message(
        message.chat.id,
        f"⚔️ **PVP CHALLENGE**\n\n"
        f"🥊 Challenger: {p1.first_name}\n"
        f"🛡️ Defender: {p2.first_name}\n\n"
        f"{p2.first_name}, do you accept?",
        reply_markup=markup,
        parse_mode="Markdown"
    )

# ==========================================
# 🌿 PVE SYSTEM (Wild Hunt)
# ==========================================

@bot.message_handler(commands=['hunt'])
def start_hunt(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    if not user_data['party']:
        bot.reply_to(message, "⚠️ No party found. Use /start.")
        return

    # Auto-heal leader check
    active_pet = user_data['party'][0]
    if active_pet['curr_hp'] <= 0: active_pet['curr_hp'] = active_pet['max_hp']

    enemy = engine.generate_wild_monster()
    
    # Setup PvE Battle
    battle_data = {
        "mode": "pve",
        "enemy": enemy,
        "player": active_pet,
        "p1_name": message.from_user.first_name,
        "p1_pet": active_pet, # Alias for renderer compatibility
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
# 🎮 STANDARD COMMANDS
# ==========================================

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    database.get_user(user_id)
    text = f"👋 **Welcome, {message.from_user.first_name}!**\nChoose your partner:"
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

@bot.message_handler(commands=['myparty'])
def manage_party(message):
    user_data = database.get_user(message.from_user.id)
    party = user_data['party']
    text = "👥 **ACTIVE PARTY**\n"
    markup = InlineKeyboardMarkup()
    for i, p in enumerate(party):
        text += f"{i+1}. {p['name']} (Lv.{p['level']}) - {int(p['curr_hp'])} HP\n"
        markup.add(InlineKeyboardButton(f"❌ Remove: {p['name']}", callback_data=f"party_remove_{i}"))
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['mybeast'])
def show_beasts(message):
    user_data = database.get_user(message.from_user.id)
    box = user_data['box']
    text = f"📦 **STORAGE ({len(box)})**\n\n"
    for p in box:
        text += f"▪️ {p['name']} ({p['rarity']}) - Lv.{p['level']}\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# ==========================================
# ⚡ CALLBACK HANDLER (THE BRAIN)
# ==========================================

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # --- PVP ACCEPT ---
    if action.startswith("pvp_accept_"):
        parts = action.split("_")
        challenger_id = int(parts[2])
        defender_id = int(parts[3])

        if user_id != defender_id:
            bot.answer_callback_query(call.id, "❌ This challenge is not for you!", show_alert=True)
            return

        # Setup PvP Battle
        p1_data = database.get_user(challenger_id)
        p2_data = database.get_user(defender_id)
        
        # Heal both active pets
        p1_data['party'][0]['curr_hp'] = p1_data['party'][0]['max_hp']
        p2_data['party'][0]['curr_hp'] = p2_data['party'][0]['max_hp']

        # Determine Turn
        first_turn = random.choice([challenger_id, defender_id])
        first_name = "Challenger" if first_turn == challenger_id else "Defender"

        battle_data = {
            "mode": "pvp",
            "p1_id": challenger_id,
            "p2_id": defender_id,
            "p1_name": "Challenger",
            "p2_name": "Defender",
            "p1_pet": p1_data['party'][0],
            "p2_pet": p2_data['party'][0],
            "turn": first_turn,
            "turn_name": first_name,
            "logs": ["Battle Accepted!", f"{first_name} goes first!"],
            "active": True
        }
        database.create_battle(challenger_id, battle_data) 
        
        text = engine.render_battle_board(battle_data)
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle_data), parse_mode="Markdown")
        return

    # --- MAIN BATTLE LOGIC ---
    battle = database.get_battle(user_id)
    if battle and battle['active']:
        
        # A. ATTACK BUTTON
        if action.startswith("atk_"):
            
            # 1. PVP LOGIC
            if battle['mode'] == 'pvp':
                if battle['turn'] != user_id:
                    bot.answer_callback_query(call.id, "⏳ Not your turn!", show_alert=True)
                    return
                
                # Identify self vs opponent
                if user_id == battle['p1_id']:
                    me, opp = battle['p1_pet'], battle['p2_pet']
                    my_name, next_name = battle['p1_name'], battle['p2_name']
                    next_turn = battle['p2_id']
                else:
                    me, opp = battle['p2_pet'], battle['p1_pet']
                    my_name, next_name = battle['p2_name'], battle['p1_name']
                    next_turn = battle['p1_id']

                # Calculate Move
                move_idx = int(action.split("_")[1])
                moves = me.get('moves', ["Hit"])
                move = moves[move_idx] if move_idx < len(moves) else "Hit"
                
                dmg = random.randint(10, 25)
                opp['curr_hp'] -= dmg
                battle['logs'].append(f"{my_name} used {move}! -{dmg}")
                
                # Check Win
                if opp['curr_hp'] <= 0:
                    opp['curr_hp'] = 0
                    battle['active'] = False
                    bot.edit_message_text(f"🏆 **{my_name} WINS!**\nOpponent fainted.\n♻️ Both healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                    return
                
                # Switch Turn
                battle['turn'] = next_turn
                battle['turn_name'] = next_name
                
                text = engine.render_battle_board(battle)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle), parse_mode="Markdown")
                return

            # 2. PVE LOGIC (Wild)
            else:
                # Player Hit
                move_idx = int(action.split("_")[1])
                moves = battle['player'].get('moves', ["Hit"])
                move = moves[move_idx] if move_idx < len(moves) else "Hit"
                
                dmg = random.randint(10, 25)
                battle['enemy']['curr_hp'] -= dmg
                battle['logs'].append(f"Used {move}! -{dmg}")
                
                # Animation (Hide buttons)
                temp_text = engine.render_battle_board(battle)
                bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

                # Check Win
                if battle['enemy']['curr_hp'] <= 0:
                    battle['active'] = False
                    user_data['gold'] += 100
                    for p in user_data['party']: p['curr_hp'] = p['max_hp'] # Heal
                    bot.edit_message_text(f"🏆 **VICTORY!**\nWild beast defeated!\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                    return

                # AI Turn
                time.sleep(1.2)
                e_dmg = random.randint(5, 15)
                battle['player']['curr_hp'] -= e_dmg
                battle['logs'].append(f"Enemy attacked! -{e_dmg}")

                # Check Loss
                if battle['player']['curr_hp'] <= 0:
                    battle['active'] = False
                    for p in user_data['party']: p['curr_hp'] = p['max_hp']
                    bot.edit_message_text("💀 **DEFEAT...**\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                    return

                text = engine.render_battle_board(battle)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle), parse_mode="Markdown")
                return

        # B. BAG / CATCH (PvE ONLY)
        elif action == "act_bag":
            if battle['mode'] == 'pvp':
                bot.answer_callback_query(call.id, "❌ Items disabled in PvP!")
                return

            markup = InlineKeyboardMarkup()
            for k, v in user_data['inventory'].items():
                if "orb" in k and v > 0:
                    markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"useorb_{k}"))
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

        elif action.startswith("useorb_"):
            # (Keep existing Orb logic here...)
            # For brevity, reusing the core catch logic from previous step:
            orb_key = action.replace("useorb_", "")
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
                    for p in user_data['party']: p['curr_hp'] = p['max_hp']
                    bot.edit_message_text(f"✨ **GOTCHA!**\nCaught {battle['enemy']['name']}!\nSent to {dest}.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                else:
                    battle['logs'].append("Orb failed!")
                    text = engine.render_battle_board(battle)
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle), parse_mode="Markdown")
            else:
                bot.answer_callback_query(call.id, "No orb!")

        elif action == "back_to_fight":
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle))

        elif action == "act_run":
            battle['active'] = False
            database.end_battle(user_id)
            if battle['mode'] == 'pvp':
                bot.edit_message_text("🏳️ **Surrender!**", call.message.chat.id, call.message.message_id)
            else:
                bot.edit_message_text("🏃 Escaped!", call.message.chat.id, call.message.message_id)

    # --- PVE START (FROM /hunt) ---
    if action == "confirm_fight":
        battle = database.get_battle(user_id)
        if battle:
            text = engine.render_battle_board(battle)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle), parse_mode="Markdown")

    # --- STARTER ---
    elif action.startswith("start_"):
        if user_data['party']: return
        key = action.replace("start_", "")
        if key in config.STARTERS:
            starter = config.STARTERS[key]
            new_pet = {"name": starter['name'], "element": starter['element'], "rarity": "Common", "level": 5, "max_hp": 100, "curr_hp": 100, "moves": starter['moves']}
            user_data['party'].append(new_pet)
            bot.edit_message_text(f"✅ You chose **{starter['name']}**!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

    # --- SHOP ---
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

    # --- PARTY MGR ---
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

# --- START ---
print("Bot is running...")
bot.infinity_polling()
