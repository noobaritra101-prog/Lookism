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
        output = subprocess.check_output(["git", "pull"], stderr=subprocess.STDOUT)
        result = output.decode("utf-8")
        
        if "Already up to date" in result:
            bot.edit_message_text(f"✅ **System is up to date.**\n`{result}`", message.chat.id, msg.message_id, parse_mode="Markdown")
        else:
            bot.edit_message_text(f"⬇️ **Update Pulled!**\n`{result}`\n\n🔄 Restarting...", message.chat.id, msg.message_id, parse_mode="Markdown")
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
    
    text = (
        f"👋 **Welcome, {message.from_user.first_name}!**\n\n"
        "To begin your adventure, choose your first partner:"
    )
    markup = InlineKeyboardMarkup()
    for key, data in config.STARTERS.items():
        markup.add(InlineKeyboardButton(data['name'], callback_data=f"start_{key}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['help'])
def send_help(message):
    text = (
        "📚 **COMMAND LIST**\n\n"
        "⚔️ **Adventure**\n"
        "/hunt - Search for wild monsters (Requires Party)\n"
        "/shop - Buy Orbs to catch monsters\n"
        "/bag - View your inventory\n\n"
        "👥 **Management**\n"
        "/myparty - Manage your active team (Max 3)\n"
        "/mybeast - View all caught monsters in Storage\n\n"
        "⚙️ **System**\n"
        "/start - Register/Reset\n"
        "/help - Show this menu"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['myparty'])
def manage_party(message):
    user_data = database.get_user(message.from_user.id)
    party = user_data['party']
    
    text = "👥 **ACTIVE PARTY (Max 3)**\n"
    markup = InlineKeyboardMarkup()
    
    for i, p in enumerate(party):
        text += f"{i+1}. {p['name']} (Lv.{p['level']}) - {int(p['curr_hp'])}/{int(p['max_hp'])} HP\n"
        markup.add(InlineKeyboardButton(f"❌ Remove: {p['name']}", callback_data=f"party_remove_{i}"))
        
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
    else:
        text += "\n_Party is full. Remove one to add another._"
        
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['mybeast'])
def show_beasts(message):
    user_data = database.get_user(message.from_user.id)
    box = user_data['box']
    
    if not box:
        bot.reply_to(message, "📦 **Storage is empty.**\nCatch monsters using /hunt!")
        return
        
    text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
    for p in box:
        text += f"▪️ {p['name']} ({p['rarity']}) - Lv.{p['level']}\n"
        
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['hunt'])
def start_hunt(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    # 1. Check Party
    if not user_data['party']:
        bot.reply_to(message, "⚠️ You have no active party! Use /start to pick a starter or /myparty to manage team.")
        return

    # 2. Find Active Leader (Safety Check)
    # Even with auto-heal, we ensure the code picks a valid pet
    active_pet = None
    active_index = 0
    for i, pet in enumerate(user_data['party']):
        # If HP is 0 (rare edge case), force heal it now
        if pet['curr_hp'] <= 0: pet['curr_hp'] = pet['max_hp']
        
        active_pet = pet
        active_index = i
        break
            
    # 3. Generate Encounter
    enemy = engine.generate_wild_monster()
    
    battle_data = {
        "enemy": enemy,
        "player": active_pet,
        "player_index": active_index,
        "logs": ["Encounter started!", "What will you do?"],
        "active": True
    }
    database.create_battle(user_id, battle_data)
    
    text = (
        f"⚠️ **A wild {enemy['name']} has encountered!!**\n"
        f"Rarity: {enemy['rarity']}\n"
        f"Level: {enemy['level']}\n\n"
        "Do you want to tame it?"
    )
    
    bot.send_message(message.chat.id, text, reply_markup=engine.get_encounter_markup(), parse_mode="Markdown")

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
        if user_data['party']: 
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
            user_data['party'].append(new_pet)
            bot.edit_message_text(f"✅ You chose **{starter['name']}**!\nUse /hunt to start.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        return

    # --- PARTY MANAGEMENT ---
    elif action.startswith("party_remove_"):
        idx = int(action.split("_")[2])
        if idx < len(user_data['party']):
            if len(user_data['party']) == 1:
                bot.answer_callback_query(call.id, "❌ Cannot remove the last member!", show_alert=True)
                return
            removed = user_data['party'].pop(idx)
            # Heal before moving to box
            removed['curr_hp'] = removed['max_hp']
            user_data['box'].append(removed)
            
            bot.answer_callback_query(call.id, f"Moved {removed['name']} to Storage.")
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_message(call.message.chat.id, "✅ Updated. Type /myparty again.")
            
    elif action == "party_add_menu":
        if not user_data['box']:
            bot.answer_callback_query(call.id, "Storage is empty!", show_alert=True)
            return
        markup = InlineKeyboardMarkup()
        for i, p in enumerate(user_data['box']):
            markup.add(InlineKeyboardButton(f"➕ {p['name']}", callback_data=f"party_do_add_{i}"))
        bot.edit_message_text("Select beast to add:", call.message.chat.id, call.message.message_id, reply_markup=markup)
        
    elif action.startswith("party_do_add_"):
        idx = int(action.split("_")[3])
        if len(user_data['party']) >= 3:
            bot.answer_callback_query(call.id, "Party is full!", show_alert=True)
            return
        if idx < len(user_data['box']):
            added = user_data['box'].pop(idx)
            user_data['party'].append(added)
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_message(call.message.chat.id, f"✅ Added {added['name']} to party!")

    # --- SHOP BUYING ---
    elif action.startswith("buy_"):
        item = action.replace("buy_", "")
        if item in config.ORBS:
            price = config.ORBS[item]['price']
            if user_data['gold'] >= price:
                user_data['gold'] -= price
                user_data['inventory'][item] = user_data['inventory'].get(item, 0) + 1
                bot.answer_callback_query(call.id, f"Bought {config.ORBS[item]['name']}!")
                
                markup = InlineKeyboardMarkup()
                for k, v in config.ORBS.items():
                    markup.add(InlineKeyboardButton(f"{v['name']} - {v['price']}G", callback_data=f"buy_{k}"))
                bot.edit_message_text(f"🛒 **SHOP**\nGold: {user_data['gold']} G\n\nTap to buy:", call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
            else:
                bot.answer_callback_query(call.id, "Not enough gold!", show_alert=True)
        return

    # --- CONFIRM FIGHT ---
    if action == "confirm_fight":
        battle = database.get_battle(user_id)
        if not battle: return
        text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
        return

    # --- BATTLE LOGIC ---
    battle = database.get_battle(user_id)
    if battle and battle['active']:
        
        # 1. SWITCHING
        if action == "act_switch":
            markup = InlineKeyboardMarkup()
            for i, p in enumerate(user_data['party']):
                if p['curr_hp'] > 0:
                    btn_text = f"{p['name']} ({int(p['curr_hp'])} HP)"
                    if i == battle.get('player_index', 0): btn_text += " [Active]"
                    markup.add(InlineKeyboardButton(btn_text, callback_data=f"doswap_{i}"))
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
            return

        elif action.startswith("doswap_"):
            idx = int(action.split("_")[1])
            if idx == battle.get('player_index', 0):
                bot.answer_callback_query(call.id, "Already active!")
                return
            
            battle['player'] = user_data['party'][idx]
            battle['player_index'] = idx
            battle['logs'].append(f"Switched to {battle['player']['name']}!")
            
            e_dmg = random.randint(5, 10)
            battle['player']['curr_hp'] -= e_dmg
            battle['logs'].append(f"Enemy hit incoming beast! -{e_dmg}")
            
            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
            return

        # 2. ATTACKING
        elif action.startswith("atk_"):
            move_idx = int(action.split("_")[1])
            moves = battle['player'].get('moves', ["Hit", "Hit", "Hit"])
            move_name = moves[move_idx] if move_idx < len(moves) else "Hit"
            
            dmg = random.randint(10, 25)
            battle['enemy']['curr_hp'] -= dmg
            battle['logs'].append(f"Used {move_name}! -{dmg} HP")
            
            # Hide Buttons (Animation)
            temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
            bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

            # --- VICTORY ---
            if battle['enemy']['curr_hp'] <= 0:
                battle['enemy']['curr_hp'] = 0
                battle['active'] = False
                user_data['gold'] += 100
                
                # AUTO HEAL PARTY
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                
                bot.edit_message_text(f"🏆 **VICTORY!**\nDefeated {battle['enemy']['name']}!\n💰 +100 Gold\n♻️ **Party Healed!**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            time.sleep(1.2) 

            # Enemy Hit
            e_dmg = random.randint(5, 15)
            battle['player']['curr_hp'] -= e_dmg
            battle['logs'].append(f"Enemy attacked! -{e_dmg} HP")

            # --- DEFEAT ---
            if battle['player']['curr_hp'] <= 0:
                battle['player']['curr_hp'] = 0
                battle['active'] = False
                
                # AUTO HEAL PARTY
                for p in user_data['party']: p['curr_hp'] = p['max_hp']

                bot.edit_message_text("💀 **DEFEAT...**\nYour beast fainted.\n♻️ **Party Healed!**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

        # 3. BAG / CATCH
        elif action == "act_bag":
            markup = InlineKeyboardMarkup()
            for k, v in user_data['inventory'].items():
                if "orb" in k and v > 0:
                    markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"useorb_{k}"))
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

        elif action == "back_to_fight":
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']))

        elif action.startswith("useorb_"):
            orb_key = action.replace("useorb_", "")
            
            if user_data['inventory'].get(orb_key, 0) > 0:
                user_data['inventory'][orb_key] -= 1
                if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
                
                base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
                orb_pwr = config.ORBS[orb_key]['power']
                chance = (base * orb_pwr) + 20
                
                # --- CATCH SUCCESS ---
                if random.uniform(0, 100) <= chance:
                    battle['active'] = False
                    
                    if len(user_data['party']) < 3:
                        user_data['party'].append(battle['enemy'])
                        dest = "Party"
                    else:
                        user_data['box'].append(battle['enemy'])
                        dest = "Storage"
                        
                    # AUTO HEAL PARTY
                    for p in user_data['party']: p['curr_hp'] = p['max_hp']

                    bot.edit_message_text(f"✨ **GOTCHA!**\nCaught {battle['enemy']['name']}!\nSent to {dest}.\n♻️ **Party Healed!**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                    database.end_battle(user_id)
                
                # --- CATCH FAIL ---
                else:
                    battle['logs'].append(f"Orb failed!")
                    temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
                    bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")
                    
                    time.sleep(1.0)
                    e_dmg = random.randint(5, 15)
                    battle['player']['curr_hp'] -= e_dmg
                    battle['logs'].append(f"Enemy attacked! -{e_dmg} HP")
                    
                    # Check Defeat on failed catch
                    if battle['player']['curr_hp'] <= 0:
                        battle['player']['curr_hp'] = 0
                        battle['active'] = False
                        
                        # AUTO HEAL PARTY
                        for p in user_data['party']: p['curr_hp'] = p['max_hp']

                        bot.edit_message_text("💀 **DEFEAT...**\nYou blacked out.\n♻️ **Party Healed!**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                        database.end_battle(user_id)
                        return
                    
                    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
            else:
                bot.answer_callback_query(call.id, "You don't have that orb!", show_alert=True)
        
        # 4. RUN
        elif action == "act_run":
            battle['active'] = False
            
            # AUTO HEAL PARTY
            for p in user_data['party']: p['curr_hp'] = p['max_hp']

            database.end_battle(user_id)
            bot.edit_message_text("🏃 You ran away safely.\n♻️ **Party Healed!**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

# --- START ---
print("Bot is running...")
bot.infinity_polling()
