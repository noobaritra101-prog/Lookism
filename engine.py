# engine.py
import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import monsters_data

def generate_hp_bar(current, max_val, length=10):
    if max_val <= 0: max_val = 1
    percent = max(0, min(current / max_val, 1))
    filled_len = int(length * percent)
    return "█" * filled_len + "░" * (length - filled_len)

def render_battle_board(user_name, player_pet, enemy, logs, turn_msg):
    display_logs = logs[-2:]
    while len(display_logs) < 2:
        display_logs.insert(0, "...")

    enemy_bar = generate_hp_bar(enemy['curr_hp'], enemy['max_hp'])
    player_bar = generate_hp_bar(player_pet['curr_hp'], player_pet['max_hp'])
    rarity_icon = config.RARITY_CONFIG[enemy['rarity']]['color']

    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"        **BATTLE MODE**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 *Log:*\n"
        f"▫️ {display_logs[0]}\n"
        f"▫️ {display_logs[1]}\n\n"
        
        f"➣ **{enemy['name']}** {rarity_icon}\n"
        f"➣ HP: {enemy_bar} {int(enemy['curr_hp'])}/{int(enemy['max_hp'])}\n\n"
        
        f"➣ **{user_name}**: {player_pet['name']}\n"
        f"➣ HP: {player_bar} {int(player_pet['curr_hp'])}/{int(player_pet['max_hp'])}\n\n"
        
        f"⏳ **{turn_msg}**"
    )
    return text

# --- NEW: Encounter Markup (Phase 1) ---
def get_encounter_markup():
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("⚔️ Tame it / Battle", callback_data="confirm_fight"),
        InlineKeyboardButton("🏃 Run", callback_data="act_run")
    )
    return markup

# --- Battle Markup (Phase 2) ---
def get_battle_markup(player_pet):
    moves = player_pet.get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    # Row 1: Attack Moves
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    # Row 2: Utility
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
        InlineKeyboardButton("🎒 Bag / Catch", callback_data="act_bag")
    )
    # Row 3: Run
    markup.row(InlineKeyboardButton("🏃 Run Away", callback_data="act_run"))
    return markup

def generate_wild_monster():
    # (Same as before)
    roll = random.random()
    selected_rarity = "Common"
    curr_prob = 0
    for r, data in config.RARITY_CONFIG.items():
        curr_prob += data['rate']
        if roll <= curr_prob:
            selected_rarity = r
            break
            
    candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == selected_rarity]
    if not candidates: candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == "Common"]
    
    template = random.choice(candidates)
    stats = config.RARITY_CONFIG[template['rarity']]
    base_hp = random.randint(70, 100) * stats['mult']
    
    return {
        "name": template['name'],
        "element": template['element'],
        "rarity": template['rarity'],
        "level": random.randint(3, 10),
        "max_hp": int(base_hp),
        "curr_hp": int(base_hp),
        "moves": template['moves']
    }
    
