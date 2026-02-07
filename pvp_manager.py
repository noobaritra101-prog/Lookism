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

def render_pvp_board(battle):
    logs = battle['logs'][-2:]
    while len(logs) < 2: logs.insert(0, "...")
    
    p1 = battle['p1_pet']
    p2 = battle['p2_pet']
    
    p1_bar = generate_hp_bar(p1['curr_hp'], p1['max_hp'])
    p2_bar = generate_hp_bar(p2['curr_hp'], p2['max_hp'])
    
    # EXACT LAYOUT REQUESTED
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"⚔️ **{battle['p1_name']} VS {battle['p2_name']}**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 **Log:**\n"
        f"▫️ {logs[0]}\n"
        f"▫️ {logs[1]}\n\n"
        
        f"🔴 **{battle['p1_name']}**: {p1['name']}\n"
        f"❤️ HP: {p1_bar} {int(p1['curr_hp'])}/{int(p1['max_hp'])}\n\n"
        
        f"🔵 **{battle['p2_name']}**: {p2['name']}\n"
        f"❤️ HP: {p2_bar} {int(p2['curr_hp'])}/{int(p2['max_hp'])}\n\n"
        
        f"↪️ **Current turn - {battle['turn_name']}**"
    )
    return text

def get_pvp_markup(battle):
    # Determine active pet based on whose turn it is
    if battle['turn'] == battle['p1_id']:
        active_pet = battle['p1_pet']
    else:
        active_pet = battle['p2_pet']
        
    moves = active_pet.get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    
    # Attack Rows
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
        InlineKeyboardButton("🏳️ Surrender", callback_data="pvp_surrender")
    )
    return markup

# --- LOGIC HANDLERS ---

def handle_fight_command(message, bot):
    # 1. Validation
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

    # 2. Database Check
    db1 = database.get_user(p1.id)
    db2 = database.get_user(p2.id)

    if not db1['party']:
        bot.reply_to(message, f"⚠️ {p1.first_name} needs a Party! Use /start.")
        return
    if not db2['party']:
        bot.reply_to(message, f"⚠️ {p2.first_name} hasn't started the game yet!")
        return

    # 3. Send Challenge
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("✅ Accept Battle", callback_data=f"pvp_accept_{p1.id}_{p2.id}"))
    
    bot.send_message(
        message.chat.id,
        f"⚔️ **PVP CHALLENGE**\n\n"
        f"🥊 **Challenger**: {p1.first_name}\n"
        f"🛡️ **Defender**: {p2.first_name}\n\n"
        f"{p2.first_name}, do you accept?",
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
    
    # Heal Active Pets
    p1_data['party'][0]['curr_hp'] = p1_data['party'][0]['max_hp']
    p2_data['party'][0]['curr_hp'] = p2_data['party'][0]['max_hp']

    # Get Real Names (Not just "Challenger")
    # We fetch name from the callback user for Defender, but need API for Challenger if we want exact current name.
    # For now, we store generic names or you can pass names via database if you stored them.
    # We will use "Challenger" and "Defender" as keys, but update turn name dynamically.
    
    first_turn = random.choice([challenger_id, defender_id])
    
    # Simplified names for the UI
    p1_name = "Challenger" # You can store real names in DB.py if you want
    p2_name = "Defender"   # or pass them in the initial /fight command arguments
    
    turn_name = p1_name if first_turn == challenger_id else p2_name

    battle_data = {
        "mode": "pvp",
        "p1_id": challenger_id,
        "p2_id": defender_id,
        "p1_name": p1_name,
        "p2_name": p2_name,
        "p1_pet": p1_data['party'][0],
        "p2_pet": p2_data['party'][0],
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
    
    # 1. Turn Check
    if battle['turn'] != user_id:
        bot.answer_callback_query(call.id, "⏳ Not your turn!", show_alert=True)
        return

    # 2. Identify Attacker/Defender
    if user_id == battle['p1_id']:
        me, opp = battle['p1_pet'], battle['p2_pet']
        my_name, next_name = battle['p1_name'], battle['p2_name']
        next_turn = battle['p2_id']
    else:
        me, opp = battle['p2_pet'], battle['p1_pet']
        my_name, next_name = battle['p2_name'], battle['p1_name']
        next_turn = battle['p1_id']

    # 3. Calculate Damage
    move_idx = int(action.split("_")[1])
    moves = me.get('moves', ["Hit"])
    move = moves[move_idx] if move_idx < len(moves) else "Hit"
    
    dmg = random.randint(10, 25)
    opp['curr_hp'] -= dmg
    battle['logs'].append(f"{my_name} used {move}! -{dmg}")

    # 4. Win Check
    if opp['curr_hp'] <= 0:
        opp['curr_hp'] = 0
        battle['active'] = False
        bot.edit_message_text(f"🏆 **{my_name} WINS!**\nOpponent fainted.\n♻️ Both parties healed.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        
        # Heal both
        database.get_user(battle['p1_id'])['party'][0]['curr_hp'] = database.get_user(battle['p1_id'])['party'][0]['max_hp']
        database.get_user(battle['p2_id'])['party'][0]['curr_hp'] = database.get_user(battle['p2_id'])['party'][0]['max_hp']
        
        database.end_battle(user_id)
        return

    # 5. Next Turn
    battle['turn'] = next_turn
    battle['turn_name'] = next_name
    
    text = render_pvp_board(battle)
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_pvp_markup(battle), parse_mode="Markdown")

def handle_surrender(call, bot, battle):
    battle['active'] = False
    loser = call.from_user.first_name
    bot.edit_message_text(f"🏳️ **{loser} Surrendered!**\nBattle ended.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
    database.end_battle(call.from_user.id)
