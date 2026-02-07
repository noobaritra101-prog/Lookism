import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

# --- RENDERING (PvP Specific) ---
def generate_hp_bar(current, max_val, length=10):
    if max_val <= 0: max_val = 1
    percent = max(0, min(current / max_val, 1))
    filled_len = int(length * percent)
    return "█" * filled_len + "░" * (length - filled_len)

def get_party_status_icon(party):
    """Returns a string like 🔴🔴💀 representing alive/dead members"""
    icons = ""
    for p in party:
        if p['curr_hp'] > 0:
            icons += "🔴" # Alive
        else:
            icons += "💀" # Fainted
    return icons

def render_pvp_board(battle):
    logs = battle['logs'][-2:]
    while len(logs) < 2: logs.insert(0, "...")
    
    # Get Active Pets based on index
    p1_active = battle['p1_party'][battle['p1_idx']]
    p2_active = battle['p2_party'][battle['p2_idx']]
    
    p1_bar = generate_hp_bar(p1_active['curr_hp'], p1_active['max_hp'])
    p2_bar = generate_hp_bar(p2_active['curr_hp'], p2_active['max_hp'])
    
    p1_status = get_party_status_icon(battle['p1_party'])
    p2_status = get_party_status_icon(battle['p2_party'])

    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"⚔️ **{battle['p1_name']} VS {battle['p2_name']}**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 **Log:**\n"
        f"▫️ {logs[0]}\n"
        f"▫️ {logs[1]}\n\n"
        
        f"👤 **{battle['p2_name']}** [{p2_status}]\n"
        f"🔻 **{p2_active['name']}**\n"
        f"❤️ HP: {p2_bar} {int(p2_active['curr_hp'])}/{int(p2_active['max_hp'])}\n\n"
        
        f"👤 **{battle['p1_name']}** [{p1_status}]\n"
        f"🔺 **{p1_active['name']}**\n"
        f"❤️ HP: {p1_bar} {int(p1_active['curr_hp'])}/{int(p1_active['max_hp'])}\n\n"
        
        f"↪️ **Current turn: {battle['turn_name']}**"
    )
    return text

def get_pvp_markup(battle):
    # Determine active pet moves
    if battle['turn'] == battle['p1_id']:
        active_pet = battle['p1_party'][battle['p1_idx']]
    else:
        active_pet = battle['p2_party'][battle['p2_idx']]
        
    moves = active_pet.get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    
    # Row 1: Attacks
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    # Row 2: Utils
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
        InlineKeyboardButton("🔄 Switch", callback_data="pvp_switch_menu")
    )
    # Row 3: Surrender
    markup.row(InlineKeyboardButton("🏳️ Surrender", callback_data="pvp_surrender"))
    return markup

# --- CORE LOGIC ---

def handle_fight_command(message, bot):
    if not message.reply_to_message:
        bot.reply_to(message, "⚠️ **PvP Error**: Reply to a user to fight them!")
        return

    p1 = message.from_user
    p2 = message.reply_to_message.from_user

    if p2.is_bot:
        bot.reply_to(message, "🤖 You can't fight bots!")
        return
    if p1.id == p2.id:
        bot.reply_to(message, "🤡 You can't fight yourself.")
        return

    # Database Check
    db1 = database.get_user(p1.id)
    db2 = database.get_user(p2.id)

    if not db1['party']:
        bot.reply_to(message, f"⚠️ {p1.first_name} needs a Party! Use /start.")
        return
    if not db2['party']:
        bot.reply_to(message, f"⚠️ {p2.first_name} hasn't started the game yet!")
        return

    # Send Invite
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("✅ Accept Battle", callback_data=f"pvp_accept_{p1.id}_{p2.id}"))
    
    bot.send_message(
        message.chat.id,
        f"⚔️ **PVP CHALLENGE**\n\n"
        f"👤 {p1.first_name} VS {p2.first_name} 👤\n\n"
        f"Waiting for {p2.first_name} to accept...",
        reply_markup=markup,
        parse_mode="Markdown"
    )

def start_battle(call, bot):
    parts = call.data.split("_")
    challenger_id = int(parts[2])
    defender_id = int(parts[3])
    user_id = call.from_user.id

    if user_id != defender_id:
        bot.answer_callback_query(call.id, "❌ Not for you!", show_alert=True)
        return

    p1_data = database.get_user(challenger_id)
    p2_data = database.get_user(defender_id)
    
    # Heal ALL pets in both parties for the fight
    for p in p1_data['party']: p['curr_hp'] = p['max_hp']
    for p in p2_data['party']: p['curr_hp'] = p['max_hp']

    # Get Names
    try: p1_real_name = bot.get_chat(challenger_id).first_name
    except: p1_real_name = "Player 1"
    p2_real_name = call.from_user.first_name

    first_turn = random.choice([challenger_id, defender_id])
    turn_name = p1_real_name if first_turn == challenger_id else p2_real_name

    battle_data = {
        "mode": "pvp",
        "p1_id": challenger_id,
        "p2_id": defender_id,
        "p1_name": p1_real_name,
        "p2_name": p2_real_name,
        
        "p1_party": p1_data['party'], # Full Party Reference
        "p2_party": p2_data['party'],
        
        "p1_idx": 0, # Current Active Index
        "p2_idx": 0,
        
        "turn": first_turn,
        "turn_name": turn_name,
        "logs": ["Battle Accepted!", f"{turn_name} goes first!"],
        "active": True
    }
    database.create_battle(challenger_id, battle_data)
    
    text = render_pvp_board(battle_data)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_pvp_markup(battle_data), parse_mode="Markdown")

def handle_turn(call, bot, battle):
    user_id = call.from_user.id
    action = call.data
    
    if battle['turn'] != user_id:
        bot.answer_callback_query(call.id, "⏳ Not your turn!", show_alert=True)
        return

    # Identify Actors
    if user_id == battle['p1_id']:
        me_party = battle['p1_party']
        opp_party = battle['p2_party']
        me_idx = battle['p1_idx']
        opp_idx = battle['p2_idx']
        
        my_name = battle['p1_name']
        next_name = battle['p2_name']
        next_turn = battle['p2_id']
    else:
        me_party = battle['p2_party']
        opp_party = battle['p1_party']
        me_idx = battle['p2_idx']
        opp_idx = battle['p1_idx']
        
        my_name = battle['p2_name']
        next_name = battle['p1_name']
        next_turn = battle['p1_id']

    me_pet = me_party[me_idx]
    opp_pet = opp_party[opp_idx]

    # Damage Logic
    move_idx = int(action.split("_")[1])
    moves = me_pet.get('moves', ["Hit"])
    move = moves[move_idx] if move_idx < len(moves) else "Hit"
    
    dmg = random.randint(10, 25)
    opp_pet['curr_hp'] -= dmg
    battle['logs'].append(f"{my_name}'s {me_pet['name']} used {move}! -{dmg}")

    # --- FAINT CHECK ---
    if opp_pet['curr_hp'] <= 0:
        opp_pet['curr_hp'] = 0
        
        # Check if Opponent has any pets left
        alive_indices = [i for i, p in enumerate(opp_party) if p['curr_hp'] > 0]
        
        if not alive_indices:
            # GAME OVER - ALL DEAD
            battle['active'] = False
            bot.edit_message_text(
                f"🏆 **{my_name} WINS THE MATCH!**\n{next_name}'s whole party fainted.\n♻️ Both teams healed.",
                call.message.chat.id, call.message.message_id, parse_mode="Markdown"
            )
            
            # Heal and End
            for p in battle['p1_party']: p['curr_hp'] = p['max_hp']
            for p in battle['p2_party']: p['curr_hp'] = p['max_hp']
            database.end_battle(user_id)
            return
        
        else:
            # FORCE SWITCH (Auto for now)
            next_pet_idx = alive_indices[0]
            if user_id == battle['p1_id']:
                battle['p2_idx'] = next_pet_idx
            else:
                battle['p1_idx'] = next_pet_idx
            
            battle['logs'].append(f"{next_name}'s beast fainted! Sent out {opp_party[next_pet_idx]['name']}!")
            # Turn passes to the person who just switched? Or back to attacker?
            # Standard: Attacker used turn. Opponent switches. Now Opponent turn.
            
    # Pass Turn
    battle['turn'] = next_turn
    battle['turn_name'] = next_name
    
    text = render_pvp_board(battle)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_pvp_markup(battle), parse_mode="Markdown")

# --- SWITCHING LOGIC ---

def handle_switch_menu(call, bot, battle):
    user_id = call.from_user.id
    if battle['turn'] != user_id:
        bot.answer_callback_query(call.id, "⏳ Not your turn!", show_alert=True)
        return
        
    if user_id == battle['p1_id']:
        party = battle['p1_party']
        current_idx = battle['p1_idx']
    else:
        party = battle['p2_party']
        current_idx = battle['p2_idx']
        
    markup = InlineKeyboardMarkup()
    for i, p in enumerate(party):
        if p['curr_hp'] > 0:
            status = "✅" if i != current_idx else "⏺️ (Active)"
            markup.add(InlineKeyboardButton(f"{p['name']} ({int(p['curr_hp'])} HP) {status}", callback_data=f"pvp_doswap_{i}"))
            
    markup.add(InlineKeyboardButton("🔙 Back", callback_data="pvp_back"))
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=markup)

def handle_swap(call, bot, battle):
    user_id = call.from_user.id
    target_idx = int(call.data.split("_")[2])
    
    if user_id == battle['p1_id']:
        if target_idx == battle['p1_idx']: return
        battle['p1_idx'] = target_idx
        pet_name = battle['p1_party'][target_idx]['name']
        next_turn = battle['p2_id']
        next_name = battle['p2_name']
    else:
        if target_idx == battle['p2_idx']: return
        battle['p2_idx'] = target_idx
        pet_name = battle['p2_party'][target_idx]['name']
        next_turn = battle['p1_id']
        next_name = battle['p1_name']

    battle['logs'].append(f"Switched to {pet_name}!")
    
    # Switching costs turn
    battle['turn'] = next_turn
    battle['turn_name'] = next_name
    
    text = render_pvp_board(battle)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_pvp_markup(battle), parse_mode="Markdown")

def handle_back_to_fight(call, bot, battle):
    bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=get_pvp_markup(battle))

def handle_surrender(call, bot, battle):
    battle['active'] = False
    loser = call.from_user.first_name
    bot.edit_message_text(f"🏳️ **{loser} Surrendered!**\nBattle ended.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    database.end_battle(call.from_user.id)
