# engine.py
import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import monsters_data  # <--- IMPORT THE NEW FILE

def generate_hp_bar(current, max_val, length=10):
    """Generates visual bar: ███████░░░"""
    if max_val <= 0: max_val = 1
    percent = max(0, min(current / max_val, 1))
    filled_len = int(length * percent)
    return "█" * filled_len + "░" * (length - filled_len)

def render_battle_board(user_name, player_pet, enemy, logs, turn_msg):
    """Creates the text UI with HP bars and Logs."""
    display_logs = logs[-2:]
    while len(display_logs) < 2:
        display_logs.insert(0, "...")

    enemy_bar = generate_hp_bar(enemy['curr_hp'], enemy['max_hp'])
    player_bar = generate_hp_bar(player_pet['curr_hp'], player_pet['max_hp'])
    
    rarity_icon = config.RARITY_CONFIG[enemy['rarity']]['color']

    text = (
        f"A wild **{enemy['name']}** has encountered !!\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"        **ENCOUNTER MODE**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 *Log:*\n"
        f"▫️ {display_logs[0]}\n"
        f"▫️ {display_logs[1]}\n\n"
        
        f"➣ **{enemy['name']}** [{enemy['element']}]\n"
        f"➣ Rarity: {enemy['rarity']} {rarity_icon}\n"
        f"➣ Level : {enemy['level']}\n"
        f"➣ HP    : {enemy_bar} {int(enemy['curr_hp'])}/{int(enemy['max_hp'])}\n\n"
        
        f"➣ **{user_name}**: {player_pet['name']}\n"
        f"➣ Level : {player_pet['level']}\n"
        f"➣ HP    : {player_bar} {int(player_pet['curr_hp'])}/{int(player_pet['max_hp'])}\n\n"
        
        f"⏳ **Current turn : {turn_msg}**"
    )
    return text

def get_battle_markup(player_pet):
    """Generates the main battle buttons."""
    moves = player_pet.get('moves', ["Hit", "Hit", "Hit"]) # Safety fallback
    markup = InlineKeyboardMarkup()
    # Row 1
    markup.row(
        InlineKeyboardButton("💫 Tame it", callback_data="act_tame"),
        InlineKeyboardButton("🏃 Run", callback_data="act_run")
    )
    # Row 2
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    # Row 3
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
        InlineKeyboardButton("🎒 Backpack", callback_data="act_bag")
    )
    return markup

def generate_wild_monster():
    """
    1. Selects a Rarity based on probability.
    2. Picks a specific monster from monsters_data.py that matches that rarity.
    """
    # 1. Determine Rarity
    roll = random.random()
    selected_rarity = "Common"
    curr_prob = 0
    for r, data in config.RARITY_CONFIG.items():
        curr_prob += data['rate']
        if roll <= curr_prob:
            selected_rarity = r
            break
    
    # 2. Filter DB for this Rarity
    candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == selected_rarity]
    
    # Fallback: If no monster exists for that rarity, pick a random Common
    if not candidates:
        candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == "Common"]
    
    # 3. Pick the Monster
    monster_template = random.choice(candidates)
    
    # 4. Calculate Stats based on Config Logic
    stats = config.RARITY_CONFIG[monster_template['rarity']]
    base_hp = random.randint(70, 100) * stats['mult']
    
    return {
        "name": monster_template['name'],
        "element": monster_template['element'],
        "rarity": monster_template['rarity'],
        "level": random.randint(3, 10),
        "max_hp": int(base_hp),
        "curr_hp": int(base_hp),
        "moves": monster_template['moves']
    }
