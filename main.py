import telebot
import os
import sys
import subprocess
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# IMPORT MANAGERS
import config
import database
import engine       # Rendering for PvE/Dungeon
import pvp_manager  # Multiplayer Logic
import pve_manager  # Wild Hunt Logic
import party_manager # Party & Storage
import shop_manager  # Shop & Inventory
import dungeon_manager # New Dungeon System

bot = telebot.TeleBot(config.BOT_TOKEN)

# ===========================
# 🛡️ SYSTEM COMMANDS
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
        bot.reply_to(message, "⚠️ Reply to a user.")
        return
    database.add_sudo(message.reply_to_message.from_user.id)
    bot.reply_to(message, "✅ Sudo added.")

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    if not database.is_sudo(message.from_user.id): return
    if "on" in message.text.lower():
        database.max_all_users()
        bot.reply_to(message, "🌍 **GLOBAL BETA ON**")
    else:
        data = database.get_user(message.from_user.id)
        data['gold'] = 999999999
        for k in config.ORBS: data['inventory'][k] = 999
        bot.reply_to(message, "🛠 **BETA MODE ON**")

# ===========================
# 🏰 DUNGEON COMMANDS
# ===========================

@bot.message_handler(commands=['dungeon'])
def dungeon_command(message):
    # Only allowed in Private Chats
    if message.chat.type != "private":
        bot.reply_to(message, "❌ **Dungeons are dangerous!**\nPlease enter alone in DMs.")
        return
        
    user_data = database.get_user(message.from_user.id)
    if not user_data['party']:
        bot.reply_to(message, "⚠️ You need a party to enter a dungeon!")
        return
        
    dungeon_manager.generate_dungeon_lobby(message, bot)

@bot.message_handler(commands=['dexit'])
def dexit_command(message):
    user_id = message.from_user.id
    battle = database.get_battle(user_id)
    
    if battle and battle.get('mode') == 'dungeon':
        battle['active'] = False
        database.end_battle(user_id)
        # Full heal on exit/abandon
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
    
    if len(message.text.split()) > 1 and message.text.split()[1] == "hunt":
        pve_manager.start_hunt(message, bot)
        return

    if user_data['party']:
        bot.send_message(message.chat.id, "👋 **Welcome back!**", parse_mode="Markdown")
        return

    text = f"👋 **Welcome!** Choose your partner:"
    markup = InlineKeyboardMarkup()
    for key, data in config.STARTERS.items():
        markup.add(InlineKeyboardButton(data['name'], callback_data=f"start_{key}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

# ===========================
# ⚡ CALLBACK ROUTER
# ===========================

@bot.callback_query_handler(func=lambda call: True)
def callback_router(call):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # --- ROUTE 1: DUNGEON ACTIONS ---
    if action.startswith("dungeon_"):
        battle = database.get_battle(user_id)
        
        # Lobby Entry
        if "enter" in action:
            dungeon_manager.enter_dungeon(call, bot)
            
        # Battle Actions (Only if active battle exists)
        elif battle and battle['active']:
            if action == "dungeon_fight_start":
                # Render Battle Board
                text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=dungeon_manager.get_dungeon_battle_markup(battle), parse_mode="Markdown")
            
            elif "atk_" in action:
                dungeon_manager.handle_dungeon_turn(call, bot, battle)
                
            elif action == "dungeon_bag":
                # Show Orbs
                markup = InlineKeyboardMarkup()
                for k, v in user_data['inventory'].items():
                    if "orb" in k and v > 0:
                        markup.add(InlineKeyboardButton(f"{config.ORBS[k]['name']} (x{v})", callback_data=f"dungeon_orb_{k}"))
                markup.add(InlineKeyboardButton("🔙 Back", callback_data="dungeon_fight_start"))
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
                
            elif "orb_" in action:
                dungeon_manager.handle_catch(call, bot, battle)
                
            elif action == "dungeon_switch":
                # Switch Menu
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
                # Re-render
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

    # --- ROUTE 5: BATTLE (PvP or PvE) ---
    battle = database.get_battle(user_id)
    if battle and battle['active']:
        
        # Attack (Shared)
        if action.startswith("atk_"):
            if battle['mode'] == 'pvp':
                pvp_manager.handle_turn(call, bot, battle)
            else:
                pve_manager.handle_turn(call, bot, battle)
            return

        # PvE Specifics
        if battle['mode'] == 'pve':
            if action == "act_bag":
                # Show simplified bag for battle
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

    # --- ROUTE 6: SYSTEM ACTIONS ---
    if action == "confirm_fight":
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
