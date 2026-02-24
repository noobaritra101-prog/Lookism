import random
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import database

# ===========================
# ⚔️ COMBAT MATH & LOGIC
# ===========================

def clean_element(element_string):
    """Removes emojis from elements to match the dictionary (e.g., 'Fire 🔥' -> 'Fire')"""
    if not element_string: return "Normal"
    return element_string.split()[0]

def calculate_damage(attacker, defender, move):
    """
    Calculates damage using the official RPG formula.
    Returns: (final_damage, type_multiplier, is_miss)
    """
    # 1. Extract & Calculate Stats (with backwards compatibility for old saves)
    level = attacker.get('level', 5)
    atk = attacker.get('stats', {}).get('atk') or (level * 10 + 50)
    defense = defender.get('stats', {}).get('def') or (defender.get('level', 5) * 10 + 50)
    
    move_power = move.get('power', 40)
    move_element = clean_element(move.get('element', 'Normal'))
    
    atk_element = clean_element(attacker.get('element', 'Normal'))
    def_element = clean_element(defender.get('element', 'Normal'))

    # 2. Status Modifiers
    active_statuses = attacker.get('statuses', {})
    if 'Burn' in active_statuses:
        atk *= config.STATUS_EFFECTS['Burn']['attack_multiplier']
    if 'Fear' in active_statuses:
        atk *= config.STATUS_EFFECTS['Fear']['attack_multiplier']

    def_statuses = defender.get('statuses', {})
    shield_mult = 1.0
    if 'Shield' in def_statuses:
        shield_mult = config.STATUS_EFFECTS['Shield']['damage_taken_multiplier']
    if 'Drench' in def_statuses and move_element == "Electric":
        shield_mult *= config.STATUS_EFFECTS['Drench']['electric_damage_taken']

    # 3. Type Multiplier (Weakness/Resistance)
    type_mult = 1.0
    if move_element in config.TYPE_CHART and def_element in config.TYPE_CHART[move_element]:
        type_mult = config.TYPE_CHART[move_element][def_element]

    # 4. STAB (Same Type Attack Bonus)
    stab = 1.2 if move_element == atk_element else 1.0

    # 5. Core Damage Formula
    random_factor = random.uniform(0.90, 1.00)
    base_dmg = (((level * 2 / 5 + 2) * move_power * (atk / max(1, defense))) / 50 + 2)
    final_dmg = int(base_dmg * type_mult * stab * shield_mult * random_factor)

    # 6. Accuracy Check (with Blind Status)
    miss_chance = 1.0 - (move.get('accuracy', 100) / 100.0)
    if 'Blind' in active_statuses:
        miss_chance += config.STATUS_EFFECTS['Blind']['miss_chance']
        
    is_miss = random.random() < miss_chance

    return (0 if is_miss else max(1, final_dmg), type_mult, is_miss)

# ===========================
# 🧪 STATUS EFFECT SYSTEM
# ===========================

def apply_status(target, status_name, logs):
    """Applies a status to a monster if it doesn't already have it."""
    if 'statuses' not in target:
        target['statuses'] = {}
        
    if status_name not in target['statuses']:
        target['statuses'][status_name] = config.STATUS_EFFECTS[status_name]['duration']
        logs.append(f"⚠️ {target['name']} is inflicted with {status_name}!")

def process_pre_turn(entity, logs):
    """Checks for turn-skipping statuses before an attack."""
    if 'statuses' not in entity: return False
    
    statuses = entity['statuses']
    skip_turn = False
    
    if 'Stun' in statuses and random.random() < config.STATUS_EFFECTS['Stun']['skip_chance']:
        logs.append(f"⚡ {entity['name']} is paralyzed by Stun and can't move!")
        skip_turn = True
        
    if 'Fear' in statuses and random.random() < config.STATUS_EFFECTS['Fear']['skip_chance']:
        logs.append(f"👻 {entity['name']} is too scared to attack!")
        skip_turn = True

    return skip_turn

def process_post_turn(entity, logs):
    """Applies Damage-Over-Time, Heals, and reduces status durations."""
    if 'statuses' not in entity: return
    
    statuses = entity['statuses']
    expired = []
    
    for status, duration in statuses.items():
        effect_data = config.STATUS_EFFECTS[status]
        
        # Apply DoT
        if 'dot' in effect_data:
            dmg = int(entity['max_hp'] * effect_data['dot'])
            entity['curr_hp'] -= dmg
            logs.append(f"🩸 {entity['name']} took {dmg} damage from {status}.")
            
        # Apply Heal (Blessing)
        if 'heal' in effect_data:
            heal = int(entity['max_hp'] * effect_data['heal'])
            entity['curr_hp'] = min(entity['max_hp'], entity['curr_hp'] + heal)
            logs.append(f"✨ {entity['name']} recovered {heal} HP from Blessing.")
            
        # Reduce Duration
        statuses[status] -= 1
        if statuses[status] <= 0:
            expired.append(status)
            
    # Clean up expired statuses
    for status in expired:
        del statuses[status]
        logs.append(f"💨 {entity['name']}'s {status} wore off.")

# ===========================
# 🎲 MONSTER GENERATION
# ===========================

def generate_wild_monster():
    # 1. Rarity Roll
    roll = random.random()
    rarity = "Common"
    if roll < 0.001: rarity = "Sacred"
    elif roll < 0.006: rarity = "Mythic"
    elif roll < 0.016: rarity = "Legendary"
    elif roll < 0.106: rarity = "Epic"
    elif roll < 0.406: rarity = "Rare"
    
    # 2. Fetch from PostgreSQL (Fallback if DB is unavailable/empty)
    try:
        monster_data = database.get_random_monster(rarity)
    except:
        monster_data = None
        
    level = random.randint(1, 5)

    if not monster_data:
        # Robust Fallback to ensure game never breaks
        mult = config.RARITY_CONFIG[rarity]['mult']
        hp = int(100 * mult + (level * 10))
        return {
            "name": f"Wild {rarity} Slime",
            "element": "Earth 🌍",
            "rarity": rarity,
            "level": level,
            "max_hp": hp,
            "curr_hp": hp,
            "stats": {"atk": int(50*mult), "def": int(40*mult), "spd": int(50*mult)},
            "moves_data": [{"name": "Tackle", "power": 40, "element": "Normal", "accuracy": 100, "unlock_level": 1}],
            "statuses": {}
        }

    # 3. Calculate Final Stats
    base_hp = monster_data['stats']['hp']
    max_hp = int((base_hp * 2 * level / 100) + level + 100) 
    
    return {
        "name": monster_data['name'],
        "element": monster_data['element'],
        "rarity": monster_data['rarity'],
        "level": level,
        "max_hp": max_hp,
        "curr_hp": max_hp,
        "stats": monster_data['stats'],
        "moves_data": monster_data['moves_detailed'],
        "image": monster_data.get('image'),
        "statuses": {}
    }

# ===========================
# 🎨 UI RENDERING
# ===========================

def render_battle_board(p1_name, p1_pet, p2_pet, logs, status_text):
    def hp_bar(curr, max_hp):
        if max_hp <= 0: max_hp = 1
        pct = max(0, min(1, curr / max_hp))
        filled = int(10 * pct)
        return "█" * filled + "░" * (10 - filled)

    # Generate Status Icons string
    def get_status_icons(entity):
        icons = {"Burn": "🔥", "Drench": "💧", "Stun": "⚡", "Root": "🌍", "Poison": "☠️", "Blind": "🌑", "Fear": "👻", "Shield": "🛡️", "Blessing": "✨"}
        active = entity.get('statuses', {})
        if not active: return ""
        return " | " + "".join([icons.get(s, "❕") for s in active.keys()])

    log_text = "\n".join(logs[-4:]) # Show last 4 logs for better visibility of statuses
    
    return (
        f"⚔️ **BATTLE START** ⚔️\n\n"
        f"🔴 **{p2_pet['name']}** (Lv.{p2_pet['level']}){get_status_icons(p2_pet)}\n"
        f"HP: {hp_bar(p2_pet['curr_hp'], p2_pet['max_hp'])} ({int(p2_pet['curr_hp'])}/{int(p2_pet['max_hp'])})\n\n"
        f"🆚\n\n"
        f"🔵 **{p1_name}'s {p1_pet['name']}** (Lv.{p1_pet['level']}){get_status_icons(p1_pet)}\n"
        f"HP: {hp_bar(p1_pet['curr_hp'], p1_pet['max_hp'])} ({int(p1_pet['curr_hp'])}/{int(p1_pet['max_hp'])})\n\n"
        f"📝 **Log:**\n`{log_text}`\n\n"
        f"👉 **{status_text}**"
    )

# ===========================
# 🎮 KEYBOARDS
# ===========================

def get_encounter_markup():
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("⚔️ Fight", callback_data="confirm_fight"), InlineKeyboardButton("🏃 Run", callback_data="act_run"))
    return markup

def get_battle_markup(pet):
    """Dynamic keyboard that hides/locks moves based on the beast's current level."""
    markup = InlineKeyboardMarkup()
    
    # 1. Check beast level against unlock requirements
    unlocked_moves = []
    current_level = pet.get('level', 1)
    
    if 'moves_data' in pet:
        for move in pet['moves_data']:
            # If move has no unlock_level, assume it's unlocked at 1
            if current_level >= move.get('unlock_level', 1):
                unlocked_moves.append(move['name'])
    else:
        # Fallback for old saves
        unlocked_moves = pet.get('moves', ["Hit"])

    # 2. Pad with "🔒 Locked" if they don't have 3 unlocked moves yet
    while len(unlocked_moves) < 3: 
        unlocked_moves.append("🔒 Locked")
    
    # 3. Build the buttons. If locked, we send a dud callback.
    btn1_data = "atk_0" if "Locked" not in unlocked_moves[0] else "ignore"
    btn2_data = "atk_1" if "Locked" not in unlocked_moves[1] else "ignore"
    btn3_data = "atk_2" if "Locked" not in unlocked_moves[2] else "ignore"

    markup.row(
        InlineKeyboardButton(f"⚔️ {unlocked_moves[0]}", callback_data=btn1_data), 
        InlineKeyboardButton(f"⚔️ {unlocked_moves[1]}", callback_data=btn2_data)
    )
    markup.row(
        InlineKeyboardButton(f"⚔️ {unlocked_moves[2]}", callback_data=btn3_data), 
        InlineKeyboardButton("🔄 Switch", callback_data="act_switch")
    )
    markup.row(
        InlineKeyboardButton("🎒 Bag / Catch", callback_data="act_bag"), 
        InlineKeyboardButton("🏃 Run", callback_data="act_run")
    )
    return markup
