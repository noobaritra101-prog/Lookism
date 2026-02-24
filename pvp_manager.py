import random
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config
import engine

# ===========================
# ⚔️ PVP INITIALIZATION
# ===========================

def handle_fight_command(message, bot):
    """Generates the challenge message in the group/chat."""
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    if not user_data['party']:
        bot.reply_to(message, "⚠️ You need a beast in your party to fight!")
        return
        
    # Heal challenger fully before match
    for p in user_data['party']: 
        p['curr_hp'] = p['max_hp']
        p['statuses'] = {}
        
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("⚔️ Accept Challenge", callback_data=f"pvp_accept_{user_id}"))
    
    bot.reply_to(message, f"🥊 **{message.from_user.first_name}** is looking for a battle!\nWho dares to accept?", reply_markup=markup, parse_mode="Markdown")

def start_battle(call, bot):
    """Triggers when Player 2 clicks 'Accept Challenge'."""
    p1_id = int(call.data.replace("pvp_accept_", ""))
    p2_id = call.from_user.id
    
    if p1_id == p2_id:
        bot.answer_callback_query(call.id, "❌ You cannot fight yourself!", show_alert=True)
        return
        
    p1_data = database.get_user(p1_id)
    p2_data = database.get_user(p2_id)
    
    if not p2_data['party']:
        bot.answer_callback_query(call.id, "❌ You have no beasts!", show_alert=True)
        return
        
    # Heal Accepter fully before match
    for p in p2_data['party']: 
        p['curr_hp'] = p['max_hp']
        p['statuses'] = {}
        
    # Create Battle State
    battle_data = {
        "mode": "pvp",
        "active": True,
        "p1_id": p1_id,
        "p2_id": p2_id,
        "p1_name": "Player 1", # Default fallback
        "p2_name": call.from_user.first_name,
        "p1_pet_idx": 0,
        "p2_pet_idx": 0,
        "p1_pet": p1_data['party'][0],
        "p2_pet": p2_data['party'][0],
        "turn": p1_id, # P1 attacks first
        "logs": ["🥊 The battle begins!"]
    }
    
    # Extract P1's name from the original message
    if call.message.reply_to_message:
        battle_data['p1_name'] = call.message.reply_to_message.from_user.first_name
        
    database.create_battle(p1_id, battle_data)
    render_pvp_board(call, bot, battle_data)

# ===========================
# 🎨 PVP UI RENDERER (NEW AESTHETIC)
# ===========================

def generate_pvp_text(battle, override_turn_text=None):
    """Generates the new custom PvP Board UI String."""
    def hp_bar(curr, max_hp):
        if max_hp <= 0: max_hp = 1
        pct = max(0, min(1, curr / max_hp))
        filled = int(10 * pct)
        return "▰" * filled + "▱" * (10 - filled)

    def get_status_icons(entity):
        icons = {"Burn": "🔥", "Drench": "💧", "Stun": "⚡", "Root": "🌍", "Poison": "☠️", "Blind": "🌑", "Fear": "👻", "Shield": "🛡️", "Blessing": "✨"}
        active = entity.get('statuses', {})
        if not active: return ""
        return " " + ", ".join([f"{icons.get(s, '')}{s}" for s in active.keys()])

    p1 = battle['p1_pet']
    p2 = battle['p2_pet']
    
    # Clean emojis out of the element for the board
    e1 = engine.clean_element(p1.get('element', 'Normal'))
    e2 = engine.clean_element(p2.get('element', 'Normal'))
    
    # Format the battle logs
    log_text = "\n".join(battle['logs'][-4:])
    
    # Turn Tracker or End Message
    turn_text = override_turn_text
    if not turn_text:
        turn_name = battle['p1_name'] if battle['turn'] == battle['p1_id'] else battle['p2_name']
        turn_text = f"📍 Current Turn: {turn_name}"

    return (
        f"━━━━━⚔️ 𝗣𝘃𝗣 𝗕𝗔𝗧𝗧𝗟𝗘 ⚔️━━━━━\n"
        f" Player 1: {battle['p1_name']}\n"
        f"🔴 {p1['name']} 〔Lv.{p1['level']}〕\n"
        f"❤️ HP {hp_bar(p1['curr_hp'], p1['max_hp'])} {int(p1['curr_hp'])} / {int(p1['max_hp'])}\n"
        f"⚡ Element: {e1}\n"
        f"🧪 Status:{get_status_icons(p1)}\n"
        f"━━━━━━━━VS━━━━━━━━\n"
        f" Player 2: {battle['p2_name']}\n"
        f"🔵 {p2['name']} 〔Lv.{p2['level']}〕\n"
        f"❤️ HP {hp_bar(p2['curr_hp'], p2['max_hp'])} {int(p2['curr_hp'])} / {int(p2['max_hp'])}\n"
        f"⚡ Element: {e2}\n"
        f"🧪 Status:{get_status_icons(p2)}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📜 𝗕𝗔𝗧𝗧𝗟𝗘 𝗟𝗢𝗚\n\n"
        f"{log_text}\n\n"
        f"{turn_text}"
    )

def get_pvp_markup(battle):
    """Dynamic keyboard showing moves ONLY for the player whose turn it is."""
    markup = InlineKeyboardMarkup()
    
    active_id = battle['turn']
    is_p1 = (active_id == battle['p1_id'])
    active_pet = battle['p1_pet'] if is_p1 else battle['p2_pet']
    
    # Extract Move Names
    if 'moves_data' in active_pet and active_pet['moves_data']:
        moves = [m['name'] for m in active_pet['moves_data']]
    else:
        moves = active_pet.get('moves', ["Hit", "Hit", "Hit"])
        
    while len(moves) < 3: moves.append("-")
    
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
        InlineKeyboardButton("🔄 Switch", callback_data="pvp_switch_menu")
    )
    markup.row(
        InlineKeyboardButton("🏳️ Surrender", callback_data="pvp_surrender")
    )
    return markup

def render_pvp_board(call, bot, battle):
    """Renders the shared battle UI."""
    text = generate_pvp_text(battle)
    
    # No markdown parse mode needed here to prevent unescaped usernames from breaking the code
    bot.edit_message_text(
        text, call.message.chat.id, call.message.message_id, 
        reply_markup=get_pvp_markup(battle)
    )

# ===========================
# ⚔️ BATTLE TURN LOGIC
# ===========================

def try_apply_status(attacker, defender, move, logs):
    """20% chance to apply a status effect based on the move's element"""
    move_elem = engine.clean_element(move.get('element', 'Normal'))
    status_map = {v['element']: k for k, v in config.STATUS_EFFECTS.items()}
    
    if move_elem in status_map and random.random() < 0.20:
        status_name = status_map[move_elem]
        if status_name not in defender.get('statuses', {}):
            defender.setdefault('statuses', {})[status_name] = config.STATUS_EFFECTS[status_name]['duration']
            logs.append(f"⚠️ {defender['name']} is inflicted with {status_name}!")

def auto_swap_dead_pet(user_id, battle, is_p1):
    """Automatically swaps to the next living pet if current dies. Returns True if wiped out."""
    user_data = database.get_user(user_id)
    living_pets = [i for i, p in enumerate(user_data['party']) if p['curr_hp'] > 0]
    
    if not living_pets:
        return True # Wipeout
        
    next_idx = living_pets[0]
    next_pet = user_data['party'][next_idx]
    
    if is_p1:
        battle['p1_pet_idx'] = next_idx
        battle['p1_pet'] = next_pet
        battle['logs'].append(f"🔄 {battle['p1_name']} sent out {next_pet['name']}!")
    else:
        battle['p2_pet_idx'] = next_idx
        battle['p2_pet'] = next_pet
        battle['logs'].append(f"🔄 {battle['p2_name']} sent out {next_pet['name']}!")
        
    return False

def handle_turn(call, bot, battle):
    user_id = call.from_user.id
    
    # 1. Turn Authentication
    if battle['turn'] != user_id:
        bot.answer_callback_query(call.id, "⏳ It is not your turn!", show_alert=True)
        return
        
    is_p1 = (user_id == battle['p1_id'])
    
    attacker_name = battle['p1_name'] if is_p1 else battle['p2_name']
    defender_name = battle['p2_name'] if is_p1 else battle['p1_name']
    
    atk_pet = battle['p1_pet'] if is_p1 else battle['p2_pet']
    def_pet = battle['p2_pet'] if is_p1 else battle['p1_pet']
    
    if len(battle['logs']) > 6: battle['logs'].clear()
    
    # 2. Pre-Turn Processing (Stun/Fear Skip)
    skip_turn = engine.process_pre_turn(atk_pet, battle['logs'])
    
    # 3. Execution
    if not skip_turn:
        move_idx = int(call.data.split("_")[1])
        
        if 'moves_data' in atk_pet and move_idx < len(atk_pet['moves_data']):
            move = atk_pet['moves_data'][move_idx]
        else:
            move_name = atk_pet.get('moves', ["Hit"])[move_idx] if move_idx < len(atk_pet.get('moves', [])) else "Hit"
            move = {"name": move_name, "power": 40, "element": "Normal", "accuracy": 100}
            
        # 💥 CALCULATE DAMAGE
        dmg, type_mult, is_miss = engine.calculate_damage(atk_pet, def_pet, move)
        
        if is_miss:
            battle['logs'].append(f"💨 {atk_pet['name']} missed!")
        else:
            def_pet['curr_hp'] -= dmg
            log_txt = f"🔥 {atk_pet['name']} used {move['name'].upper()}\n💥 {dmg} Damage Dealt!"
            if type_mult > 1.0: log_txt += " (Super Effective!)"
            elif type_mult < 1.0: log_txt += " (Not very effective...)"
            battle['logs'].append(log_txt)
            
            try_apply_status(atk_pet, def_pet, move, battle['logs'])

    # 4. Post-Turn Processing (Burn/Poison DoT)
    engine.process_post_turn(atk_pet, battle['logs'])

    # 5. Death Checks & Auto-Swaps
    defender_wiped = False
    attacker_wiped = False
    
    if def_pet['curr_hp'] <= 0:
        defender_id = battle['p2_id'] if is_p1 else battle['p1_id']
        defender_wiped = auto_swap_dead_pet(defender_id, battle, not is_p1)
        
    if atk_pet['curr_hp'] <= 0:
        attacker_id = battle['p1_id'] if is_p1 else battle['p2_id']
        attacker_wiped = auto_swap_dead_pet(attacker_id, battle, is_p1)

    # 6. Win / Loss Resolution
    if defender_wiped or attacker_wiped:
        battle['active'] = False
        winner_name = attacker_name if defender_wiped else defender_name
        
        for uid in [battle['p1_id'], battle['p2_id']]:
            for p in database.get_user(uid)['party']: 
                p['curr_hp'] = p['max_hp']; p['statuses'] = {}
                
        text = generate_pvp_text(battle, f"🏆 {winner_name} WINS!")
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
        database.end_battle(battle['p1_id'])
        return

    # 7. Toggle Turn & Render
    battle['turn'] = battle['p2_id'] if is_p1 else battle['p1_id']
    render_pvp_board(call, bot, battle)

# ===========================
# 🔄 SWITCHING & UTILS
# ===========================

def handle_switch_menu(call, bot, battle):
    user_id = call.from_user.id
    if battle['turn'] != user_id:
        bot.answer_callback_query(call.id, "⏳ Not your turn!", show_alert=True)
        return
        
    is_p1 = (user_id == battle['p1_id'])
    active_pet = battle['p1_pet'] if is_p1 else battle['p2_pet']
    
    if 'Root' in active_pet.get('statuses', {}):
        bot.answer_callback_query(call.id, "🌍 Your beast is Rooted and cannot be switched!", show_alert=True)
        return

    user_data = database.get_user(user_id)
    markup = InlineKeyboardMarkup()
    for i, p in enumerate(user_data['party']):
        if p['curr_hp'] > 0:
            markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP)", callback_data=f"pvp_doswap_{i}"))
            
    markup.add(InlineKeyboardButton("🔙 Back", callback_data="pvp_back"))
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

def handle_swap(call, bot, battle):
    user_id = call.from_user.id
    if battle['turn'] != user_id: return
    
    is_p1 = (user_id == battle['p1_id'])
    idx = int(call.data.split("_")[2])
    user_data = database.get_user(user_id)
    new_pet = user_data['party'][idx]
    
    if is_p1:
        battle['p1_pet']['statuses'] = {} 
        battle['p1_pet_idx'] = idx
        battle['p1_pet'] = new_pet
        battle['logs'].append(f"🔄 {battle['p1_name']} switched to {new_pet['name']}!")
    else:
        battle['p2_pet']['statuses'] = {}
        battle['p2_pet_idx'] = idx
        battle['p2_pet'] = new_pet
        battle['logs'].append(f"🔄 {battle['p2_name']} switched to {new_pet['name']}!")
        
    battle['turn'] = battle['p2_id'] if is_p1 else battle['p1_id']
    render_pvp_board(call, bot, battle)

def handle_back_to_fight(call, bot, battle):
    user_id = call.from_user.id
    if battle['turn'] != user_id: return
    render_pvp_board(call, bot, battle)

def handle_surrender(call, bot, battle):
    user_id = call.from_user.id
    if user_id not in [battle['p1_id'], battle['p2_id']]: return
    
    is_p1 = (user_id == battle['p1_id'])
    surrenderer = battle['p1_name'] if is_p1 else battle['p2_name']
    winner = battle['p2_name'] if is_p1 else battle['p1_name']
    
    battle['active'] = False
    
    for uid in [battle['p1_id'], battle['p2_id']]:
        for p in database.get_user(uid)['party']: p['curr_hp'] = p['max_hp']; p['statuses'] = {}
            
    text = generate_pvp_text(battle, f"🏳️ {surrenderer} surrendered!\n🏆 {winner} WINS!")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
    database.end_battle(battle['p1_id'])
