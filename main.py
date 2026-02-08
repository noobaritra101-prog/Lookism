import telebot
import os
import sys
import subprocess
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ==========================================
# 🧩 MODULE IMPORTS
# ==========================================
import config
import database
import engine           
import pvp_manager      
import pve_manager      
import dungeon_manager  
import party_manager    
import shop_manager     
import profile_manager  

# Initialize Bot
bot = telebot.TeleBot(config.BOT_TOKEN)

# ==========================================
# 🛡️ SYSTEM COMMANDS
# ==========================================

@bot.message_handler(commands=['restart'])
def restart_bot(message):
    if not database.is_sudo(message.from_user.id): return
    bot.reply_to(message, "🔄 **Restarting...**")
    os.execl(sys.executable, sys.executable, *sys.argv)

@bot.message_handler(commands=['beta'])
def beta_mode(message):
    if not database.is_sudo(message.from_user.id): return
    database.max_all_users()
    bot.reply_to(message, "🛠 **BETA MODE: MAXED RESOURCES**")

# ==========================================
# 🎮 GAME COMMANDS
# ==========================================

@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    if len(message.text.split()) > 1 and message.text.split()[1] == "hunt":
        pve_manager.start_hunt(message, bot)
        return

    if user_data['party']:
        bot.send_message(message.chat.id, f"👋 Welcome back, {message.from_user.first_name}!")
        return

    text = f"👋 **Welcome!** Choose your starter:"
    markup = InlineKeyboardMarkup()
    for key, data in config.STARTERS.items():
        markup.add(InlineKeyboardButton(data['name'], callback_data=f"start_{key}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['hunt'])
def hunt_command(message):
    pve_manager.start_hunt(message, bot)

@bot.message_handler(commands=['bag'])
def bag_command(message):
    shop_manager.open_bag(message, bot)

@bot.message_handler(commands=['shop'])
def shop_command(message):
    shop_manager.open_shop(message, bot)

@bot.message_handler(commands=['profile'])
def profile_command(message):
    profile_manager.show_profile(message, bot)

@bot.message_handler(commands=['stats'])
def stats_command(message):
    profile_manager.show_beast_stats(message, bot)

@bot.message_handler(commands=['myparty'])
def party_command(message):
    party_manager.manage_party(message, bot)

@bot.message_handler(commands=['fight'])
def fight_command(message):
    pvp_manager.handle_fight_command(message, bot)

@bot.message_handler(commands=['dexit'])
def dexit_command(message):
    user_id = message.from_user.id
    database.end_battle(user_id)
    bot.reply_to(message, "🏳️ **Dungeon Abandoned.** Party healed.")

# ==========================================
# ⚡ THE ROUTER (CALLBACK HANDLER)
# ==========================================

@bot.callback_query_handler(func=lambda call: True)
def callback_router(call):
    try:
        user_id = call.from_user.id
        user_data = database.get_user(user_id)
        battle = database.get_battle(user_id)
        action = call.data

        # =========================================
        # 🔴 PRIORITY 1: BATTLE CONFIRMATION
        # =========================================
        if action == "confirm_fight":
            if battle and battle['active']:
                text = engine.render_battle_board(
                    call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN"
                )
                bot.edit_message_text(
                    text, call.message.chat.id, call.message.message_id, 
                    reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown"
                )
            else:
                bot.answer_callback_query(call.id, "⚠️ Battle expired.", show_alert=True)
            return

        # =========================================
        # 🟠 PRIORITY 2: BATTLE ACTIONS (Bag, Run, Switch)
        # =========================================
        # We check these globally so they don't get stuck behind other logic
        
        if action == "act_bag":
            if not battle or not battle['active']:
                bot.answer_callback_query(call.id, "⚠️ No active battle.", show_alert=True)
                return
            
            # Show Orbs
            markup = InlineKeyboardMarkup()
            has_orb = False
            for k, v in user_data['inventory'].items():
                item_info = config.ITEMS.get(k, {})
                if item_info.get('type') == 'orb' and v > 0:
                    markup.add(InlineKeyboardButton(f"{item_info['name']} (x{v})", callback_data=f"useorb_{k}"))
                    has_orb = True
            
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            
            if not has_orb:
                bot.answer_callback_query(call.id, "You have no orbs!", show_alert=True)
            
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
            return

        if action.startswith("useorb_"):
            if battle and battle['active']:
                pve_manager.handle_catch(call, bot, battle)
            else:
                bot.answer_callback_query(call.id, "⚠️ Battle is over.", show_alert=True)
            return

        if action == "act_run":
            if battle: 
                battle['active'] = False
                database.end_battle(user_id)
            bot.edit_message_text("🏃 **You ran away safely.**", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            return

        if action == "back_to_fight":
            if battle and battle['active']:
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']))
            return

        # =========================================
        # 🟡 PRIORITY 3: ATTACKS (PvE & PvP)
        # =========================================
        if action.startswith("atk_"):
            if battle and battle['active']:
                if battle['mode'] == 'pvp':
                    pvp_manager.handle_turn(call, bot, battle)
                else:
                    pve_manager.handle_turn(call, bot, battle) # Handles PvE & Dungeon attacks
            else:
                bot.answer_callback_query(call.id, "⚠️ Battle ended.", show_alert=True)
            return

        if action == "act_switch":
            if not battle: return
            markup = InlineKeyboardMarkup()
            for i, p in enumerate(user_data['party']):
                if p['curr_hp'] > 0:
                     markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP)", callback_data=f"pveswap_{i}"))
            markup.add(InlineKeyboardButton("🔙 Back", callback_data="back_to_fight"))
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)
            return

        if action.startswith("pveswap_"):
            if battle: pve_manager.handle_switch_action(call, bot, battle)
            return

        # =========================================
        # 🔵 PRIORITY 4: DUNGEON SPECIFICS
        # =========================================
        if action.startswith("dungeon_"):
            if "enter" in action:
                dungeon_manager.enter_dungeon(call, bot)
            elif battle and battle['mode'] == 'dungeon':
                 # Route specific dungeon logic if needed, 
                 # usually handled by standard atk/bag above unless custom UI used
                if action == "dungeon_fight_start":
                    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=dungeon_manager.get_dungeon_battle_markup(battle), parse_mode="Markdown")
            return

        # =========================================
        # 🟣 PRIORITY 5: MENUS (Shop, Bag, Stats)
        # =========================================
        
        # Shop
        if action.startswith("shop_"):
            shop_manager.handle_shop_callback(call, bot)
            return
        
        # Bag & Items
        if action == "open_bag_menu":
            shop_manager.open_bag(call.message, bot)
            return
        if action.startswith("use_item_"):
            item_key = action.replace("use_item_", "")
            if config.ITEMS.get(item_key, {}).get('type') == 'potion':
                profile_manager.use_item_menu(call, bot, item_key)
            return
        
        # Stats & Potions
        if action.startswith("stats_"):
            if "potion" in action: profile_manager.open_potion_menu(call, bot)
            elif "back" in action:
                idx = int(action.split("_")[2])
                profile_manager.render_stats_message(call.message.chat.id, bot, user_data['party'][idx], idx, call.message.message_id)
            return
        if action.startswith("applypot_"):
            profile_manager.apply_potion_to_beast(call, bot)
            return
            
        # Party
        if action.startswith("party_"):
            party_manager.handle_callback(call, bot)
            return

        # PvP Setup
        if action.startswith("pvp_"):
            if "accept" in action: pvp_manager.start_battle(call, bot)
            elif "switch_menu" in action: pvp_manager.handle_switch_menu(call, bot, database.get_battle(user_id))
            elif "doswap_" in action: pvp_manager.handle_swap(call, bot, database.get_battle(user_id))
            elif "back" in action: pvp_manager.handle_back_to_fight(call, bot, database.get_battle(user_id))
            elif "surrender" in action: pvp_manager.handle_surrender(call, bot, database.get_battle(user_id))
            return

        # Start (Selection)
        if action.startswith("start_"):
            if user_data['party']: return
            key = action.replace("start_", "")
            if key in config.STARTERS:
                starter = config.STARTERS[key]
                new_pet = {"name": starter['name'], "element": starter['element'], "rarity": "Common", "level": 5, "max_hp": 100, "curr_hp": 100, "moves": starter['moves']}
                user_data['party'].append(new_pet)
                bot.edit_message_text(f"✅ You chose **{starter['name']}**!\nUse /hunt to start.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            return

    except Exception as e:
        print(f"ERROR in Callback: {e}")
        # bot.answer_callback_query(call.id, "❌ An error occurred.", show_alert=True)

# --- START ---
print("Bot is running...")
bot.infinity_polling()
