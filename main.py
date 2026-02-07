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
# 🔄 SYSTEM COMMANDS (Update & Restart)
# ==========================================

@bot.message_handler(commands=['update'])
def update_bot(message):
    if message.from_user.id != config.OWNER_ID:
        bot.reply_to(message, "⛔ Only the Monarch can use this.")
        return

    msg = bot.send_message(message.chat.id, "🔄 **Checking for updates...**", parse_mode="Markdown")
    try:
        # Run git pull
        output = subprocess.check_output(["git", "pull"], stderr=subprocess.STDOUT)
        result = output.decode("utf-8")
        
        if "Already up to date" in result:
            bot.edit_message_text(f"✅ **System is up to date.**\n`{result}`", message.chat.id, msg.message_id, parse_mode="Markdown")
        else:
            bot.edit_message_text(f"⬇️ **Update Pulled!**\n`{result}`\n\n🔄 Restarting...", message.chat.id, msg.message_id, parse_mode="Markdown")
            # Restart Script
            os.execl(sys.executable, sys.executable, *sys.argv)
            
    except Exception as e:
        bot.edit_message_text(f"❌ **Update Failed**\nError: `{str(e)}`", message.chat.id, msg.message_id, parse_mode="Markdown")

@bot.message_handler(commands=['restart'])
def restart_bot(message):
    if message.from_user.id != config.OWNER_ID: return
    bot.reply_to(message, "🔄 **Restarting system...**", parse_mode="Markdown")
    os.execl(sys.executable, sys.executable, *sys.argv)

# ==========================================
# 🎮 GAME COMMANDS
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

@bot.message_handler(commands=['hunt'])
def start_hunt(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    if not user_data['team']:
        bot.reply_to(message, "⚠️ You need a partner first! Use /start")
        return

    # 1. Generate Enemy
    enemy = engine.generate_wild_monster()
    player_pet = user_data['team'][0]
    player_pet['curr_hp'] = player_pet['max_hp'] # Auto-heal
    
    # 2. Save State (Phase 1: Encounter)
    battle_data = {
        "enemy": enemy,
        "player": player_pet,
        "logs": ["Encounter started!", "What will you do?"],
        "active": True
    }
    database.create_battle(user_id, battle_data)
    
    # 3. Show ENCOUNTER UI (Phase 1)
    text = (
        f"⚠️ **A wild {enemy['name']} has encountered!!**\n"
        f"Rarity: {enemy['rarity']}\n"
        f"Level: {enemy['level']}\n\n"
        "Do you want to tame it?"
    )
    
    # Uses the new Encounter Markup (Tame / Run)
    bot.send_message(
        message.chat.id, 
        text, 
        reply_markup=engine.get_encounter_markup(), 
        parse_mode="Markdown"
    )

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

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    if message.from_user.id != config.OWNER_ID:
        bot.reply_to(message, "⛔ Only the Monarch can use this.")
        return
    data = database.get_user(message.from_user.id)
    data['gold'] = 999999999
    for k in config.ORBS:
        data['inventory'][k] = 999
    bot.reply_to(message, "🛠 **BETA MODE**: Resources Maxed.", parse_mode="Markdown")

# ==========================================
# ⚡ CALLBACK HANDLER
# ==========================================

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # --- STARTER SELECTION ---
    if action.startswith("start_"):
        if user_data['team']: 
            bot.answer_callback_query(call.id, "❌ You already have a partner!", show_alert=True)
            return

        key = action.replace("start_", "")
        if key in config.STARTERS:
            starter = config.STARTERS[key]
            new_pet = {
                "name": starter['name'], 
                "element": starter['element'], 
                "rarity": "Common", 
                "level": 5, 
                "max_hp": 100, 
                "curr_hp": 100, 
                "moves": starter['moves']
            }
            user_data['team'].append(new_pet)
            bot.edit_message_text(f"✅ You chose **{starter['name']}**!\nUse /hunt to start.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        return

    # --- SHOP BUYING ---
    elif action.startswith("buy_"):
        item = action.split("_", 1)[1]
        if item in config.ORBS:
            price = config.ORBS[item]['price']
            if user_data['gold'] >= price:
                user_data['gold'] -= price
                user_data['inventory'][item] = user_data['inventory'].get(item, 0) + 1
                bot.answer_callback_query(call.id, f"Bought {config.ORBS[item]['name']}!")
                # Refresh Shop
                markup = InlineKeyboardMarkup()
                for k, v in config.ORBS.items():
                    markup.add(InlineKeyboardButton(f"{v['name']} - {v['price']}G", callback_data=f"buy_{k}"))
                bot.edit_message_text(f"🛒 **SHOP**\nGold: {user_data['gold']} G\n\nTap to buy:", call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
            else:
                bot.answer_callback_query(call.id, "Not enough gold!", show_alert=True)
        return

    # --- ENCOUNTER: START FIGHT ---
    if action == "confirm_fight":
        battle = database.get_battle(user_id)
        if not battle or not battle['active']: return
        
        # Switch to Battle Board
        text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
        return

    # --- BATTLE LOGIC ---
    battle = database.get_battle(user_id)
    if battle and battle['active']:
        
        # 1. PLAYER ATTACKS
        if action.startswith("atk_"):
            move_idx = int(action.split("_")[1])
            move_name = battle['player']['moves'][move_idx]
            
            # A. User Hit
            dmg = random.randint(10, 25)
            battle['enemy']['curr_hp'] -= dmg
            battle['logs'].append(f"You used {move_name}! -{dmg} HP")
            
            # B. Win Check
            if battle['enemy']['curr_hp'] <= 0:
                battle['enemy']['curr_hp'] = 0
                battle['active'] = False
                user_data['gold'] += 100
                bot.edit_message_text(f"🏆 **VICTORY!**\nYou defeated {battle['enemy']['name']}!\n💰 +100 Gold", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            # C. HIDE BUTTONS (Enemy Turn Animation)
            temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
            bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")
            
            # D. WAIT (Simulate thinking)
            time.sleep(1.5)

            # E. Enemy Hit
            e_dmg = random.randint(5, 15)
            battle['player']['curr_hp'] -= e_dmg
            battle['logs'].append(f"Enemy attacked! -{e_dmg} HP")

            # F. Loss Check
            if battle['player']['curr_hp'] <= 0:
                battle['player']['curr_hp'] = 0
                battle['active'] = False
                bot.edit_message_text("💀 **DEFEAT...**\nYou blacked out.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            # G. SHOW BUTTONS AGAIN
            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

        # 2. OPEN BAG
        elif action == "act_bag":
            markup = InlineKeyboardMarkup()
            for k, v in user_data['inventory'].items():
                if "orb" in k and v > 0:
                    markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"useorb_{k}"))
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

        # 3. BACK TO MOVES
        elif action == "back_to_fight":
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']))

        # 4. USE ORB (Catch)
        elif action.startswith("useorb_"):
            orb_key = action.split("_")[1]
            if user_data['inventory'].get(orb_key, 0) > 0:
                user_data['inventory'][orb_key] -= 1
                if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
                
                # Catch Math
                base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
                chance = (base * config.ORBS[orb_key]['power']) + 20
                
                if random.uniform(0, 100) <= chance:
                    battle['active'] = False
                    user_data['team'].append(battle['enemy'])
                    bot.edit_message_text(f"✨ **GOTCHA!**\nYou caught {battle['enemy']['name']}!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                else:
                    battle['logs'].append(f"Orb broke!")
                    # Enemy attacks during failed catch attempt
                    e_dmg = random.randint(5, 15)
                    battle['player']['curr_hp'] -= e_dmg
                    battle['logs'].append(f"Enemy attacked! -{e_dmg} HP")
                    
                    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
            else:
                bot.answer_callback_query(call.id, "You don't have that orb!", show_alert=True)
        
        # 5. RUN
        elif action == "act_run":
            battle['active'] = False
            database.end_battle(user_id)
            bot.edit_message_text("🏃 You ran away safely.", call.message.chat.id, call.message.message_id)

# --- START ---
print("Bot is running...")
bot.infinity_polling()
