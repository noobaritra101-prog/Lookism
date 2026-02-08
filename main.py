import telebot
import os
import sys
import subprocess
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# IMPORT MODULES
import config
import database
import engine       # Rendering & Utils
import pvp_manager  # Multiplayer
import pve_manager  # Wild Hunt
import party_manager # Team & Storage
import shop_manager  # Shop & Bag
import dungeon_manager # Dungeon System

bot = telebot.TeleBot(config.BOT_TOKEN)

# ===========================
# 🛡️ ADMIN & SYSTEM COMMANDS
# ===========================

@bot.message_handler(commands=['update'])
def update_bot(message):
    if not database.is_sudo(message.from_user.id): return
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
    if not database.is_sudo(message.from_user.id): return
    bot.reply_to(message, "🔄 **Restarting system...**", parse_mode="Markdown")
    os.execl(sys.executable, sys.executable, *sys.argv)

@bot.message_handler(commands=['addsudo'])
def add_sudo_user(message):
    if message.from_user.id != config.OWNER_ID: return
    if not message.reply_to_message:
        bot.reply_to(message, "⚠️ Reply to a user to add them.")
        return
    database.add_sudo(message.reply_to_message.from_user.id)
    bot.reply_to(message, "✅ Sudo added.")

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    if not database.is_sudo(message.from_user.id): return
    if "on" in message.text.lower():
        database.max_all_users()
        bot.reply_to(message, "🌍 **GLOBAL BETA ACTIVATED**")
    else:
        data = database.get_user(message.from_user.id)
        data['gold'] = 999999999
        for k in config.ORBS: data['inventory'][k] = 999
        bot.reply_to(message, "🛠 **BETA MODE ACTIVATED**")

# ===========================
# 🏰 DUNGEON COMMANDS
# ===========================

@bot.message_handler(commands=['dexit'])
def dexit_command(message):
    user_id = message.from_user.id
    battle = database.get_battle(user_id)
    
    if battle and battle.get('mode') == 'dungeon':
        battle['active'] = False
        database.end_battle(user_id)
        # Full heal on abandon
        for p in database.get_user(user_id)['party']: p['curr_hp'] = p['max_hp']
        bot.reply_to(message, "🏳️ **You abandoned the dungeon.**\nParty healed.")
    else:
        bot.reply_to(message, "⚠️ You are not in a dungeon.")

# ===========================
# 🎮 GAME COMMANDS
# ===========================

@bot.message_handler(commands=['fight'])
def pvp_command(message):
    pvp_manager.handle_fight_command(message, bot)

@bot.message_handler(commands=['hunt'])
def pve_command(message):
    pve_manager.start_hunt(message, bot)

@bot.message_handler(commands=['shop'])
def shop_command(message):
    shop_manager.open_shop(message, bot)

@bot.message_handler(commands=['bag'])
def bag_command(message):
    shop_manager.open_bag(message, bot)

@bot.message_handler(commands=['myparty'])
def party_command(message):
    party_manager.manage_party(message, bot)

@bot.message_handler(commands=['mybeast'])
def beast_command(message):
    party_manager.show_beasts(message, bot)

@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    # Deep Linking for hunt
    if len(message.text.split()) > 1 and message.text.split()[1] == "hunt":
        pve_manager.start_hunt(message, bot)
        return

    if user_data['party']:
        bot.send_message(message.chat.id, "👋 **Welcome back!**", parse_mode="Markdown")
        return

    text = f"👋 **Welcome!** Choose your starter:"
    markup = InlineKeyboardMarkup()
    for key, data in config.STARTERS.items():
        markup.add(InlineKeyboardButton(data['name'], callback_data=f"start_{key}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

# ===========================
# ⚡ CALLBACK ROUTER (The Brain)
# ===========================

@bot.callback_query_handler(func=lambda call: True)
def callback_router(call):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # --- ROUTE 1: DUNGEON ACTIONS ---
    # Handled specifically by dungeon_manager
    if action.startswith("dungeon_"):
        battle = database.get_battle(user_id)
        
        # Lobby Entry
        if "enter" in action:
            dungeon_manager.enter_dungeon(call, bot)
            
        # Inside Dungeon
        elif battle and battle['active']:
            if action == "dungeon_fight_start":
                text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=dungeon_manager.get_dungeon_battle_markup(battle), parse_mode="Markdown")
            
            elif "atk_" in action:
                dungeon_manager.handle_dungeon_turn(call, bot, battle)
                
            elif action == "dungeon_bag":
                markup = InlineKeyboardMarkup()
                for k, v in user_data['inventory'].items():
                    if "orb" in k and v > 0:
                        markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"dungeon_orb_{k}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="dungeon_fight_start"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
                
            elif "orb_" in action:
                dungeon_manager.handle_catch(call, bot, battle)
                
            elif action == "dungeon_switch":
                markup = InlineKeyboardMarkup()
                for i, p in enumerate(user_data['party']):
                    if p['curr_hp'] > 0:
                         markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP)", callback_data=f"dungeonswap_{i}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="dungeon_fight_start"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
                
            elif action.startswith("dungeonswap_"):
                idx = int(action.split("_")[1])
                battle['player'] = user_data['party'][idx]
                battle['logs'].append(f"Switched to {battle['player']['name']}!")
                text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=dungeon_manager.get_dungeon_battle_markup(battle), parse_mode="Markdown")
        return

    # --- ROUTE 2: SHOP ACTIONS ---
    if action.startswith("shop_"):
        shop_manager.handle_shop_callback(call, bot)
        return

    # --- ROUTE 3: PVP ACTIONS ---
    if action.startswith("pvp_"):
        if "accept" in action: pvp_manager.start_battle(call, bot)
        elif "switch_menu" in action: pvp_manager.handle_switch_menu(call, bot, database.get_battle(user_id))
        elif "doswap_" in action: pvp_manager.handle_swap(call, bot, database.get_battle(user_id))
        elif "back" in action: pvp_manager.handle_back_to_fight(call, bot, database.get_battle(user_id))
        elif "surrender" in action: pvp_manager.handle_surrender(call, bot, database.get_battle(user_id))
        return

    # --- ROUTE 4: PARTY ACTIONS ---
    if action.startswith("party_"):
        party_manager.handle_callback(call, bot)
        return

    # --- ROUTE 5: STANDARD BATTLE (PvE & PvP) ---
    battle = database.get_battle(user_id)
    if battle and battle['active']:
        
        # Shared Attack Logic (atk_ prefix)
        if action.startswith("atk_"):
            if battle['mode'] == 'pvp':
                pvp_manager.handle_turn(call, bot, battle)
            else:
                pve_manager.handle_turn(call, bot, battle)
            return

        # PvE Specific Actions (Bag, Switch, Run, Catch)
        if battle['mode'] == 'pve':
            if action == "act_bag":
                markup = InlineKeyboardMarkup()
                for k, v in user_data['inventory'].items():
                    if "orb" in k and v > 0:
                        markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"useorb_{k}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
            
            elif action == "act_switch":
                markup = InlineKeyboardMarkup()
                for i, p in enumerate(user_data['party']):
                    if p['curr_hp'] > 0:
                         markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP)", callback_data=f"pveswap_{i}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

            elif action.startswith("pveswap_"):
                pve_manager.handle_switch_action(call, bot, battle)

            elif action == "back_to_fight":
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']))

            elif action == "act_run":
                battle['active'] = False
                database.end_battle(user_id)
                bot.edit_message_text("🏃 Escaped.", call.message.chat.id, call.message.message_id)

            elif action.startswith("useorb_"):
                pve_manager.handle_catch(call, bot, battle)

    # --- ROUTE 6: START / CONFIRM ---
    if action == "confirm_fight":
        # Confirms Normal PvE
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

# --- START ---
print("Bot is running...")
bot.infinity_polling()
