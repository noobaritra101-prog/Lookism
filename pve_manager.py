import random
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config
import engine
import dungeon_manager  # Required to trigger the dungeon lobby

def start_hunt(message, bot):
    # 1. Check if used in Private Chat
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
        bot.reply_to(message, "⚠️ You have no active party! Use /start.")
        return

    # 3. Auto-Heal Leader (QoL feature)
    active_pet = user_data['party'][0]
    if active_pet['curr_hp'] <= 0: active_pet['curr_hp'] = active_pet['max_hp']

    # ==========================================
    # 🎲 RANDOM DUNGEON TRIGGER
    # ==========================================
    # Checks the 5% chance (or whatever is set in config)
    if random.random() < config.DUNGEON_APPEAR_CHANCE:
        dungeon_manager.generate_dungeon_lobby(message, bot)
        return
    # ==========================================

    # 4. Generate Normal Wild Encounter
    enemy = engine.generate_wild_monster()
    
    battle_data = {
        "mode": "pve", 
        "enemy": enemy,
        "player": active_pet,
        "p1_name": message.from_user.first_name,
        "p1_pet": active_pet,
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

def handle_turn(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # 1. Player Attack
    move_idx = int(action.split("_")[1])
    moves = battle['player'].get('moves', ["Hit"])
    move = moves[move_idx] if move_idx < len(moves) else "Hit"
    
    dmg = random.randint(10, 25)
    battle['enemy']['curr_hp'] -= dmg
    battle['logs'].append(f"Used {move}! -{dmg}")
    
    # Render (Hide buttons for animation)
    temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
    bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

    # Win Check
    if battle['enemy']['curr_hp'] <= 0:
        battle['active'] = False
        user_data['gold'] += 100
        # Auto-heal party on win
        for p in user_data['party']: p['curr_hp'] = p['max_hp']
        bot.edit_message_text(f"🏆 **VICTORY!**\nDefeated {battle['enemy']['name']}!\n💰 +100 Gold\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(user_id)
        return

    # 2. AI Turn
    time.sleep(1.2)
    e_dmg = random.randint(5, 15)
    battle['player']['curr_hp'] -= e_dmg
    battle['logs'].append(f"Enemy attacked! -{e_dmg}")

    # Loss Check
    if battle['player']['curr_hp'] <= 0:
        battle['active'] = False
        # Auto-heal party on loss
        for p in user_data['party']: p['curr_hp'] = p['max_hp']
        bot.edit_message_text("💀 **DEFEAT...**\nYour beast fainted.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(user_id)
        return

    # Show Buttons
    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")

def handle_catch(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    orb_key = call.data.replace("useorb_", "")
    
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

def handle_switch_action(call, bot, battle):
    user_data = database.get_user(call.from_user.id)
    idx = int(call.data.split("_")[1])
    battle['player'] = user_data['party'][idx]
    battle['logs'].append(f"Switched to {battle['player']['name']}!")
    
    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
