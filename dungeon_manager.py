import random
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config
import engine
import monsters_data

# ===========================
# 🏰 DUNGEON ENTRY
# ===========================

def generate_dungeon_lobby(message, bot):
    # 1. Randomize Dungeon Type
    roll = random.random()
    if roll < 0.05: d_type = "sacred"      # 5% Chance
    elif roll < 0.20: d_type = "legendary" # 15% Chance
    else: d_type = "normal"                # 80% Chance

    d_data = config.DUNGEONS[d_type]
    
    # 2. Save Temporary State (Not active yet)
    # We embed the type in the callback data to keep it stateless until entry
    
    text = (
        "━━━━━━━━━━━━━━━━\n"
        "    **Dungeon Encountered**\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"Region        : {d_data['name']}\n"
        f"Dungeon Level : {d_data['level']}\n"
        f"Monsters      : {d_data['encounters']}\n\n"
        "⚠️ **Note**\n"
        "No orbs can be purchased after entering.\n"
        "Use /dexit to abandon the dungeon."
    )
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("☠️ Enter Dungeon", callback_data=f"dungeon_enter_{d_type}"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

def enter_dungeon(call, bot):
    user_id = call.from_user.id
    d_type = call.data.split("_")[2]
    
    # Initialize Dungeon State in DB
    battle_data = {
        "mode": "dungeon",
        "dungeon_type": d_type,
        "progress": 0,           # 0/12
        "max_progress": 12,
        "active": True,
        "logs": ["Entered the dungeon..."],
        "player": database.get_user(user_id)['party'][0] # Active pet
    }
    database.create_battle(user_id, battle_data)
    
    start_next_encounter(call, bot, battle_data)

# ===========================
# ⚔️ ENCOUNTER LOGIC
# ===========================

def start_next_encounter(call, bot, battle):
    user_id = call.from_user.id
    d_config = config.DUNGEONS[battle['dungeon_type']]
    
    battle['progress'] += 1
    current_step = battle['progress']
    max_step = battle['max_progress']
    
    # 1. GENERATE MONSTER
    if current_step == max_step:
        # BOSS FIGHT
        rarity = d_config['boss_rarity']
        is_boss = True
        name_prefix = "BOSS"
    else:
        # Normal Mob
        rarity = random.choice(d_config['allowed_rarities'])
        is_boss = False
        name_prefix = "Wild"

    # Fetch Monster Data
    candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == rarity]
    if not candidates: 
        # Fallback if DB missing rarity
        candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == "Common"]
        
    template = random.choice(candidates)
    stats = config.RARITY_CONFIG[rarity]
    
    # Dungeon Buff: Monsters are stronger than wild ones
    level_bonus = d_config['level']
    hp_buff = 1.2 if not is_boss else 2.5
    
    enemy = {
        "name": template['name'],
        "element": template['element'],
        "rarity": rarity,
        "level": random.randint(level_bonus, level_bonus + 10),
        "max_hp": int((100 * stats['mult'] * hp_buff)),
        "curr_hp": int((100 * stats['mult'] * hp_buff)),
        "moves": template['moves']
    }
    
    battle['enemy'] = enemy
    
    # 2. RENDER UI
    text = (
        f"━━━━━━━━━━━━━━━━\n"
        f"    **{d_config['name']}**\n"
        f"━━━━━━━━━━━━━━━━\n\n"
        f"A {name_prefix} **{enemy['name']}** appears!\n"
        f"Rarity: {rarity} {stats['color']}\n"
        f"Level: {enemy['level']}\n\n"
        f"Number of encounter left : ({current_step}/{max_step})"
    )
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("⚔️ Battle", callback_data="dungeon_fight_start"))
    
    # If it's a new message or edit
    if hasattr(call, 'message'):
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    else:
        bot.send_message(call.chat.id, text, reply_markup=markup, parse_mode="Markdown")

# ===========================
# 🥊 BATTLE LOOP (Modified for Dungeon)
# ===========================

def get_dungeon_battle_markup(battle):
    """
    NO RUN BUTTON. Only Fight, Switch, Bag.
    """
    moves = battle['player'].get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    
    # Row 1: Attacks
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="dungeon_atk_0"),
        InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="dungeon_atk_1")
    )
    # Row 2: Utils
    markup.row(
        InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="dungeon_atk_2"),
        InlineKeyboardButton("🔄 Switch", callback_data="dungeon_switch")
    )
    # Row 3: Bag (Catching might be allowed or disabled based on your pref, usually allowed)
    markup.row(InlineKeyboardButton("🎒 Bag / Catch", callback_data="dungeon_bag"))
    
    return markup

def handle_dungeon_turn(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # 1. PLAYER ATTACK
    if action.startswith("dungeon_atk_"):
        move_idx = int(action.split("_")[2])
        moves = battle['player'].get('moves', ["Hit"])
        move = moves[move_idx] if move_idx < len(moves) else "Hit"
        
        dmg = random.randint(15, 30) # Slightly higher base dmg for pacing
        battle['enemy']['curr_hp'] -= dmg
        battle['logs'].append(f"Used {move}! -{dmg}")
        
        # HIDE BUTTONS (Animation)
        temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
        bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

        # --- WIN CHECK ---
        if battle['enemy']['curr_hp'] <= 0:
            # Reward
            gold_reward = 200
            user_data['gold'] += gold_reward
            
            # Check if Dungeon Complete
            if battle['progress'] >= battle['max_progress']:
                # Dungeon Clear!
                battle['active'] = False
                bonus = 5000 if battle['dungeon_type'] == 'sacred' else 1000
                user_data['gold'] += bonus
                
                # Full Heal Party
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                
                bot.edit_message_text(
                    f"🏆 **DUNGEON CLEARED!**\n\nYou conquered {config.DUNGEONS[battle['dungeon_type']]['name']}!\n"
                    f"💰 Rewards: {gold_reward}G + {bonus}G Bonus!",
                    call.message.chat.id, call.message.message_id, parse_mode="Markdown"
                )
                database.end_battle(user_id)
            else:
                # Next Floor
                battle['logs'] = ["Enemy defeated!", "Moving forward..."]
                # Slight Heal for player (Dungeon perk)
                battle['player']['curr_hp'] = min(battle['player']['max_hp'], battle['player']['curr_hp'] + 20)
                
                start_next_encounter(call, bot, battle)
            return

        # --- AI TURN ---
        time.sleep(1.2)
        e_dmg = random.randint(10, 20)
        battle['player']['curr_hp'] -= e_dmg
        battle['logs'].append(f"Enemy hit! -{e_dmg}")

        # --- LOSS CHECK ---
        if battle['player']['curr_hp'] <= 0:
            # Check for other party members
            alive = [p for p in user_data['party'] if p['curr_hp'] > 0]
            if not alive:
                battle['active'] = False
                bot.edit_message_text("💀 **WIPEOUT...**\nYou were expelled from the dungeon.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                # Auto heal everyone
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                database.end_battle(user_id)
                return
            else:
                # Forced Switch
                battle['player'] = alive[0]
                battle['logs'].append(f"Leader fainted! Go {battle['player']['name']}!")

        # RENDER BOARD
        text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_dungeon_battle_markup(battle), parse_mode="Markdown")

def handle_catch(call, bot, battle):
    # Same catching logic, but routing to dungeon UI
    # For brevity, reusing basic math, but if caught, move to next floor
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    orb_key = call.data.replace("dungeon_orb_", "")
    
    if user_data['inventory'].get(orb_key, 0) > 0:
        user_data['inventory'][orb_key] -= 1
        if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
        
        base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
        orb_pwr = config.ORBS[orb_key]['power']
        chance = (base * orb_pwr) + 10 # Harder to catch in dungeon
        
        if random.uniform(0, 100) <= chance:
            # Caught!
            if len(user_data['party']) < 3:
                user_data['party'].append(battle['enemy'])
            else:
                user_data['box'].append(battle['enemy'])
            
            # Check Dungeon Progress
            if battle['progress'] >= battle['max_progress']:
                battle['active'] = False
                user_data['gold'] += 5000
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                bot.edit_message_text(f"✨ **GOTCHA!**\nBoss Caught & Dungeon Cleared!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
                database.end_battle(user_id)
            else:
                # Next floor
                battle['logs'] = ["Caught it!", "Moving deeper..."]
                start_next_encounter(call, bot, battle)
        else:
            battle['logs'].append("Orb failed!")
            # Enemy attacks free
            battle['player']['curr_hp'] -= 15
            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_dungeon_battle_markup(battle), parse_mode="Markdown")
