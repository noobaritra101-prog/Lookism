import random
import time
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config
import engine
import monsters_data

# ... (generate_dungeon_lobby and enter_dungeon remain the same) ...
def generate_dungeon_lobby(message, bot):
    # 1. Randomize Dungeon Type
    roll = random.random()
    if roll < 0.05: d_type = "sacred"
    elif roll < 0.20: d_type = "legendary"
    else: d_type = "normal"

    d_data = config.DUNGEONS[d_type]
    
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
    battle_data = {
        "mode": "dungeon",
        "dungeon_type": d_type,
        "progress": 0,
        "max_progress": config.DUNGEONS[d_type]['encounters'],
        "active": True,
        "logs": ["Entered the dungeon..."],
        "player": database.get_user(user_id)['party'][0]
    }
    database.create_battle(user_id, battle_data)
    start_next_encounter(call, bot, battle_data)

def start_next_encounter(call, bot, battle):
    user_id = call.from_user.id
    d_config = config.DUNGEONS[battle['dungeon_type']]
    
    battle['progress'] += 1
    current_step = battle['progress']
    max_step = battle['max_progress']
    
    if current_step == max_step:
        rarity = d_config['boss_rarity']
        name_prefix = "BOSS"
        is_boss = True
    else:
        rarity = random.choice(d_config['allowed_rarities'])
        name_prefix = "Wild"
        is_boss = False

    candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == rarity]
    if not candidates: candidates = [m for m in monsters_data.MONSTER_DB if m['rarity'] == "Common"]
        
    template = random.choice(candidates)
    stats = config.RARITY_CONFIG[rarity]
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
    
    # ⚠️ THIS IS CRITICAL: Uses send_message to ensure new bubble for each floor
    if hasattr(call, 'message'):
        bot.send_message(call.message.chat.id, text, reply_markup=markup, parse_mode="Markdown")
    else:
        bot.send_message(call.chat.id, text, reply_markup=markup, parse_mode="Markdown")

def get_dungeon_battle_markup(battle):
    moves = battle['player'].get('moves', ["Hit", "Hit", "Hit"])
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton(f"⚔️ {moves[0]}", callback_data="dungeon_atk_0"), InlineKeyboardButton(f"⚔️ {moves[1]}", callback_data="dungeon_atk_1"))
    markup.row(InlineKeyboardButton(f"⚔️ {moves[2]}", callback_data="dungeon_atk_2"), InlineKeyboardButton("🔄 Switch", callback_data="dungeon_switch"))
    markup.row(InlineKeyboardButton("🎒 Bag / Catch", callback_data="dungeon_bag"))
    return markup

def handle_dungeon_turn(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    action = call.data

    # Player Attack
    move_idx = int(action.split("_")[2])
    moves = battle['player'].get('moves', ["Hit"])
    move = moves[move_idx] if move_idx < len(moves) else "Hit"
    
    dmg = random.randint(15, 30)
    battle['enemy']['curr_hp'] -= dmg
    battle['logs'].append(f"Used {move}! -{dmg}")
    
    temp_text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "ENEMY TURN...")
    bot.edit_message_text(temp_text, call.message.chat.id, call.message.message_id, reply_markup=None, parse_mode="Markdown")

    if battle['enemy']['curr_hp'] <= 0:
        gold_reward = 200
        user_data['gold'] += gold_reward
        bot.edit_message_text(f"✅ **Victory!**\nDefeated {battle['enemy']['name']} (+{gold_reward}G)", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

        if battle['progress'] >= battle['max_progress']:
            battle['active'] = False
            bonus = 5000 if battle['dungeon_type'] == 'sacred' else 1000
            user_data['gold'] += bonus
            for p in user_data['party']: p['curr_hp'] = p['max_hp']
            bot.send_message(call.message.chat.id, f"🏆 **DUNGEON CLEARED!**\nRewards: {bonus}G!", parse_mode="Markdown")
            database.end_battle(user_id)
        else:
            battle['logs'] = ["Enemy defeated!", "Moving forward..."]
            battle['player']['curr_hp'] = min(battle['player']['max_hp'], battle['player']['curr_hp'] + 20)
            start_next_encounter(call, bot, battle)
        return

    time.sleep(1.2)
    e_dmg = random.randint(10, 20)
    battle['player']['curr_hp'] -= e_dmg
    battle['logs'].append(f"Enemy hit! -{e_dmg}")

    if battle['player']['curr_hp'] <= 0:
        alive = [p for p in user_data['party'] if p['curr_hp'] > 0]
        if not alive:
            battle['active'] = False
            bot.edit_message_text("💀 **WIPEOUT...**\nExpelled from dungeon.", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
            for p in user_data['party']: p['curr_hp'] = p['max_hp']
            database.end_battle(user_id)
            return
        else:
            battle['player'] = alive[0]
            battle['logs'].append(f"Leader fainted! Go {battle['player']['name']}!")

    text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_dungeon_battle_markup(battle), parse_mode="Markdown")

def handle_catch(call, bot, battle):
    user_id = call.from_user.id
    user_data = database.get_user(user_id)
    orb_key = call.data.replace("dungeon_orb_", "")
    
    if user_data['inventory'].get(orb_key, 0) > 0:
        user_data['inventory'][orb_key] -= 1
        if user_data['inventory'][orb_key] == 0: del user_data['inventory'][orb_key]
        
        base = config.RARITY_CONFIG[battle['enemy']['rarity']]['catch_rate']
        orb_pwr = config.ORBS[orb_key]['power']
        chance = (base * orb_pwr) + 10
        
        if random.uniform(0, 100) <= chance:
            if len(user_data['party']) < 3: user_data['party'].append(battle['enemy'])
            else: user_data['box'].append(battle['enemy'])
            
            bot.edit_message_text(f"✨ **GOTCHA!**\nCaught {battle['enemy']['name']}!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")

            if battle['progress'] >= battle['max_progress']:
                battle['active'] = False
                user_data['gold'] += 5000
                for p in user_data['party']: p['curr_hp'] = p['max_hp']
                bot.send_message(call.message.chat.id, "🏆 **DUNGEON CLEARED!**", parse_mode="Markdown")
                database.end_battle(user_id)
            else:
                battle['logs'] = ["Caught it!", "Moving deeper..."]
                start_next_encounter(call, bot, battle)
        else:
            battle['logs'].append("Orb failed!")
            battle['player']['curr_hp'] -= 15
            text = engine.render_battle_board(call.from_user.first_name, battle['player'], battle['enemy'], battle['logs'], "YOUR TURN")
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=get_dungeon_battle_markup(battle), parse_mode="Markdown")
    else:
        bot.answer_callback_query(call.id, "No orb left!")
