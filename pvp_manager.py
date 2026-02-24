import random
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config
import engine
import dungeon_manager
import profile_manager

# ===========================
# 🌲 WILD HUNT START
# ===========================

def start_hunt(message, bot):
    # 1. Check if used in DMs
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

    # 3. Auto-Heal & Status Clear for Leader
    active_pet = user_data['party'][0]
    if active_pet['curr_hp'] <= 0: active_pet['curr_hp'] = active_pet['max_hp']
    active_pet['statuses'] = {} # Clear statuses before new fight

    # ==========================================
    # 🎲 RANDOM DUNGEON TRIGGER
    # ==========================================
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
        "logs": ["Encounter started!", "What will you do?"],
        "active": True
    }
    database.create_battle(user_id, battle_data)
    
    text = (
        f"⚠️ **Wild {enemy['name']} appeared!**\n"
        f"Rarity: {enemy['rarity']} | Lv.{enemy['level']}\n\n"
        "Do you want to tame it or fight?"
    )
    
    # If the monster has an image URL from the database, send a photo instead
    if enemy.get('image'):
        bot.send_photo(message.chat.id, enemy['image'], caption=text, reply_markup=engine.get_encounter_markup(), parse_mode="Markdown")
    else:
        bot.send_message(message.chat.id, text, reply_markup=engine.get_encounter_markup(), parse_mode="Markdown")

# ===========================
# ⚔️ BATTLE TURN LOGIC
# ===========================

def try_apply_status(attacker, defender, move, logs):
    """20% chance to apply a status effect based on the move's element"""
    move_elem = engine.clean_element(move.get('element', 'Normal'))
    
    # Map elements to their respective statuses
    status_map = {v['element']: k for k, v in config.STATUS_EFFECTS.items()}
    
    if move_elem in status_map and random.random() < 0.20:
        status_name = status_map[move_elem]
        if status_name not in defender.get('statuses', {}):
            defender.setdefault('statuses', {})[status_name] = config.STATUS_EFFECTS[status_name]['duration']
            logs.append(f"⚠️ {defender['name']} is inflicted with {status_name}!")

def handle_turn(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    p_pet = battle['player']
    e_pet = battle['enemy']
    logs = battle['logs']
    
    # Clear old logs to prevent clutter
    if len(logs) > 6: logs.clear()

    # --- 1. PRE-TURN PROCESSING (PLAYER) ---
    skip_p_turn = engine.process_pre_turn(p_pet, logs)

    # --- 2. PLAYER ATTACK ---
    if not skip_p_turn:
        move_idx = int(action.split("_")[1])
        
        # Compatibility check for older saves without moves_data
        if 'moves_data' in p_pet and move_idx < len(p_pet['moves_data']):
            move = p_pet['moves_data'][move_idx]
        else:
            move_name = p_pet.get('moves', ["Hit"])[move_idx] if move_idx < len(p_pet.get('moves', [])) else "Hit"
            move = {"name": move_name, "power": 40, "element": "Normal", "accuracy": 100}
        
        # 💥 CALCULATE DAMAGE
        dmg, type_mult, is_miss = engine.calculate_damage(p_pet, e_pet, move)
        
        if is_miss:
            logs.append(f"💨 {p_pet['name']} used {move['name']} but missed!")
        else:
            e_pet['curr_hp'] -= dmg
            log_txt = f"⚔️ {p_pet['name']} used {move['name']} for {dmg} dmg!"
            if type_mult > 1.0: log_txt += " (Super Effective!)"
            elif type_mult < 1.0: log_txt += " (Not very effective...)"
            logs.append(log_txt)
            
            # Status Application Chance
            try_apply_status(p_pet, e_pet, move, logs)

    # Temporary UI update to hide buttons and show "ENEMY TURN..."
    temp_text = engine.render_battle_board(call.from_user.first_name, p_pet, e_pet, logs, "ENEMY TURN...")
    bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

    # --- 3. WIN CHECK ---
    if e_pet['curr_hp'] <= 0:
        battle['active'] = False
        gold_won = random.randint(50, 150)
        user_data['gold'] += gold_won
        
        # Heal party & give Player XP
        for p in user_data['party']: 
            p['curr_hp'] = p['max_hp']
            p['statuses'] = {}
        profile_manager.add_player_xp(user_id, 15, bot, call.message.chat.id)
        
        bot.edit_message_text(f"🏆 **VICTORY!**\nDefeated {e_pet['name']}!\n💰 +{gold_won} Gold\n✨ +15 Player XP\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(user_id)
        return

    # Delay for visual pacing
    time.sleep(1.2)

    # --- 4. PRE-TURN PROCESSING (ENEMY) ---
    skip_e_turn = engine.process_pre_turn(e_pet, logs)

    # --- 5. ENEMY ATTACK ---
    if not skip_e_turn:
        if 'moves_data' in e_pet and e_pet['moves_data']:
            e_move = random.choice(e_pet['moves_data'])
        else:
            e_move = {"name": "Tackle", "power": 40, "element": "Normal", "accuracy": 100}
            
        e_dmg, e_mult, e_miss = engine.calculate_damage(e_pet, p_pet, e_move)
        
        if e_miss:
            logs.append(f"💨 Enemy {e_pet['name']} used {e_move['name']} but missed!")
        else:
            p_pet['curr_hp'] -= e_dmg
            log_txt = f"💥 Enemy used {e_move['name']} for {e_dmg} dmg!"
            if e_mult > 1.0: log_txt += " (Super Effective!)"
            logs.append(log_txt)
            
            # Status Application Chance
            try_apply_status(e_pet, p_pet, e_move, logs)

    # --- 6. POST-TURN PROCESSING (DoT and Heals) ---
    engine.process_post_turn(p_pet, logs)
    engine.process_post_turn(e_pet, logs)

    # --- 7. LOSS / WIN CHECK (from DoT) ---
    if p_pet['curr_hp'] <= 0:
        battle['active'] = False
        for p in user_data['party']: 
            p['curr_hp'] = p['max_hp']
            p['statuses'] = {}
        bot.edit_message_text("💀 **DEFEAT...**\nYour beast fainted.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(user_id)
        return
        
    if e_pet['curr_hp'] <= 0:
        battle['active'] = False
        gold_won = random.randint(50, 150)
        user_data['gold'] += gold_won
        for p in user_data['party']: 
            p['curr_hp'] = p['max_hp']
            p['statuses'] = {}
        profile_manager.add_player_xp(user_id, 15, bot, call.message.chat.id)
        bot.edit_message_text(f"🏆 **VICTORY!**\nDefeated {e_pet['name']}! (Fell to status)\n💰 +{gold_won} Gold\n✨ +15 Player XP\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(user_id)
        return

    # --- 8. RE-RENDER BOARD ---
    text = engine.render_battle_board(call.from_user.first_name, p_pet, e_pet, logs, "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(p_pet), parse_mode="Markdown")

# ===========================
# 🎒 CATCH & SWITCH LOGIC
# ===========================

def handle_catch(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    orb_key = call.data.replace("useorb_", "")
    
    if user_data['inventory'].get(orb_key, 0) > 0:
        # Deduct Orb
        user_data['inventory'][orb_key] -= 1
        if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
        
        # Calculate Catch Chance
        base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
        orb_pwr = config.ITEMS[orb_key]['power']
        
        # HP Bonus (Lower HP = Higher Catch Rate)
        hp_pct = battle['enemy']['curr_hp'] / max(1, battle['enemy']['max_hp'])
        hp_bonus = (1.0 - hp_pct) * 20 # Up to +20 flat percentage boost
        
        chance = (base * orb_pwr) + hp_bonus
        
        if random.uniform(0, 100) <= chance:
            battle['active'] = False
            
            # Clean up enemy before adding to party
            battle['enemy']['statuses'] = {}
            battle['enemy']['curr_hp'] = battle['enemy']['max_hp']
            
            if len(user_data['party']) < 3:
                user_data['party'].append(battle['enemy'])
                dest = "Party"
            else:
                user_data['box'].append(battle['enemy'])
                dest = "Storage Box"
                
            # Full heal team
            for p in user_data['party']: 
                p['curr_hp'] = p['max_hp']
                p['statuses'] = {}
                
            profile_manager.add_player_xp(user_id, 25, bot, call.message.chat.id) # Catching gives more XP
            
            bot.edit_message_text(f"✨ **GOTCHA!**\nCaught {battle['enemy']['name']}!\nSent to {dest}.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            database.end_battle(user_id)
        else:
            battle['logs'].append("❌ The orb failed to catch the beast!")
            # Enemy gets a free attack when orb fails
            e_pet = battle['enemy']
            if 'moves_data' in e_pet and e_pet['moves_data']:
                e_move = random.choice(e_pet['moves_data'])
            else:
                e_move = {"name": "Tackle", "power": 40, "element": "Normal", "accuracy": 100}
                
            e_dmg, _, e_miss = engine.calculate_damage(e_pet, battle['player'], e_move)
            
            if not e_miss:
                battle['player']['curr_hp'] -= e_dmg
                battle['logs'].append(f"💥 Enemy hit back with {e_move['name']} for {e_dmg} dmg!")
                
            if battle['player']['curr_hp'] <= 0:
                battle['active'] = False
                for p in user_data['party']: 
                    p['curr_hp'] = p['max_hp']
                    p['statuses'] = {}
                bot.edit_message_text("💀 **DEFEAT...**\nOrb failed & your beast fainted.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
                return

            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
    else:
        bot.answer_callback_query(call.id, "No orb left!", show_alert=True)

def handle_switch_action(call, bot, battle):
    user_data = database.get_user(call.from_user.id)
    idx = int(call.data.split("_")[1])
    
    # Check if rooted
    if 'Root' in battle['player'].get('statuses', {}):
        bot.answer_callback_query(call.id, "🌍 Your beast is Rooted and cannot switch!", show_alert=True)
        return
        
    battle['player']['statuses'] = {} # Clear statuses on switch out
    battle['player'] = user_data['party'][idx]
    battle['logs'].append(f"🔄 Switched to {battle['player']['name']}!")
    
    # Enemy gets a free hit
    e_pet = battle['enemy']
    if 'moves_data' in e_pet and e_pet['moves_data']:
        e_move = random.choice(e_pet['moves_data'])
    else:
        e_move = {"name": "Tackle", "power": 40, "element": "Normal", "accuracy": 100}
        
    e_dmg, _, e_miss = engine.calculate_damage(e_pet, battle['player'], e_move)
    
    if not e_miss:
        battle['player']['curr_hp'] -= e_dmg
        battle['logs'].append(f"💥 Enemy hit incoming beast for {e_dmg} dmg!")
        
    if battle['player']['curr_hp'] <= 0:
        battle['active'] = False
        for p in user_data['party']: p['curr_hp'] = p['max_hp']
        bot.edit_message_text("💀 **DEFEAT...**\nYour beast was killed on switch-in.\n♻️ Party Healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        database.end_battle(call.from_user.id)
        return
    
    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=engine.get_battle_markup(battle['player']), parse_mode="Markdown")
