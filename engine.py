import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import monsters_data

def generate_hp_bar(current, max_val, length=10):
    """
    Creates a visual health bar string.
    Example: ███████░░░
    """
    if max_val <= 0: max_val = 1
    percent = max(0, min(current / max_val, 1))
    filled_len = int(length * percent)
    return "█" * filled_len + "░" * (length - filled_len)

def render_battle_board(battle):
    """
    Universal renderer for both PvE and PvP battles.
    """
    mode = battle.get('mode', 'pve')
    
    # Ensure logs always have at least 2 lines to prevent UI jumping
    logs = battle['logs'][-2:]
    while len(logs) < 2: logs.insert(0, "...")
    
    # --- SETUP PLAYER 1 (The User / Challenger) ---
    p1_name = battle['p1_name']
    p1_pet = battle['p1_pet']
    p1_bar = generate_hp_bar(p1_pet['curr_hp'], p1_pet['max_hp'])

    # --- SETUP PLAYER 2 (Wild Monster or Defender) ---
    if mode == 'pvp':
        p2_name = battle['p2_name']
        p2_pet = battle['p2_pet']
        icon = "🔴" # PvP Enemy Icon
    else:
        # PvE Mode: Enemy is a wild monster dictionary
        p2_name = battle['enemy']['name']
        p2_pet = battle['enemy']
        # Get rarity icon safely
        rarity = p2_pet.get('rarity', 'Common')
        icon = config.RARITY_CONFIG.get(rarity, {}).get('color', '⚪')

    p2_bar = generate_hp_bar(p2_pet['curr_hp'], p2_pet['max_hp'])
    
    # --- DETERMINE TURN MESSAGE ---
    if mode == 'pvp':
        turn_msg = f"Waiting for {battle['turn_name']}..."
    else:
        # In PvE, if buttons are visible, it's always the player's turn
        turn_msg = "YOUR TURN"

    # --- CONSTRUCT THE TEXT ---
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"⚔️ **{p1_name} VS {p2_name}**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"📝 *Log:*\n"
        f"▫️ {logs[0]}\n"
        f"▫️ {logs[1]}\n\n"
        
        f"🧛 **{p2_name}**: {p2_pet['name']} {icon}\n"
        f"❤️ HP: {p2_bar} {int(p2_pet['curr_hp'])}/{int(p2_pet['max_hp'])}\n\n"
        
        f"👤 **{p1_name}**: {p1_pet['name']}\n"
        f"❤️ HP: {p1_bar} {int(p1_pet['curr_hp'])}/{int(p1_pet['max_hp'])}\n\n"
        
        f"⏳ **{turn_msg}**"
    )
    return text

def get_encounter_markup():
    """
    Buttons for the initial Wild Encounter screen.
    """
    markup = InlineKeyboardMarkup()
    markup.row(
        InlineKeyboardButton("⚔️ Battle / Tame", callback_data="confirm_fight"),
        InlineKeyboardButton("🏃 Run", callback_data="act_run")
    )
    return markup

def get_battle_markup(battle):
    """
    Generates battle buttons based on the current mode (PvE/PvP).
    """
    mode = battle.get('mode', 'pve')

    # Determine which pet's moves to show
    if mode == 'pvp':
        # In PvP, show moves for whoever's turn it currently is
        # (Note: The main code prevents the wrong user from clicking)
        if battle['turn'] == battle['p1_id']:
            active_pet = battle['p1_pet']
        else:
            active_pet = battle['p2_pet']
    else:
        # In PvE, always show Player's moves
        active_pet = battle['player']

    moves = active_pet.get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    
    # Row 1: Attack Moves
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="atk_1")
    )
    
    # Row 2 & 3: Context Sensitive Buttons
    if mode == 'pve':
        # PvE: Allow Switch, Bag, Run
        markup.row(
            InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
            InlineKeyboardButton("🔄 Switch", callback_data="act_switch")
        )
        markup.row(
            InlineKeyboardButton("🎒 Bag / Catch", callback_data="act_bag"),
            InlineKeyboardButton("🏃 Run", callback_data="act_run")
        )
    else:
        # PvP: No Bag, No Catching. Only Fight or Surrender.
        markup.row(
            InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="atk_2"),
            InlineKeyboardButton("🏳️ Surrender", callback_data="act_run")
        )

    return markup

def generate_wild_monster():
    """
    Generates a random wild monster based on rarity rates.
    """
    # 1. Roll for Rarity
    roll = random.random()
    selected_rarity = "Common"
    curr_prob = 0
    for r, data in config.RARITY_CONFIG.items():
        curr_prob += data['rate']
        if roll <= curr_prob:
            selected_rarity = r
            break
            
    # 2. Filter DB for that Rarity
    candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == selected_rarity]
    
    # Fallback if DB is empty for that rarity
    if not candidates:
        candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == "Common"]
    
    # 3. Create Monster Instance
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
