from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

# ===========================
# 👤 USER PROFILE
# ===========================

def show_profile(message, bot):
    user = database.get_user(message.from_user.id)
    lvl = user['player_level']
    xp = user['player_xp']
    req_xp = lvl * config.PLAYER_XP_MULTIPLIER
    
    rank_name = "Novice"
    for r_lvl, r_name in sorted(config.RANKS.items()):
        if lvl >= r_lvl: rank_name = r_name
            
    bar = generate_bar(xp, req_xp)
    
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"      👤 **TAMER PROFILE**\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"📛 **Name:** {message.from_user.first_name}\n"
        f"🏷️ **Rank:** {rank_name}\n"
        f"🆙 **Level:** {lvl}\n"
        f"✨ **XP:** {xp}/{req_xp}\n"
        f"[{bar}]\n\n"
        f"💎 **Diamonds:** {user['diamond']}\n"
        f"🟡 **Gold:** {user['gold']}\n"
        f"🐾 **Caught Beasts:** {len(user['party']) + len(user['box'])}"
    )
    
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🎒 Open Bag", callback_data="open_bag_menu"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

def add_player_xp(user_id, amount, bot, chat_id):
    user = database.get_user(user_id)
    user['player_xp'] += amount
    req_xp = user['player_level'] * config.PLAYER_XP_MULTIPLIER
    
    if user['player_xp'] >= req_xp:
        user['player_xp'] -= req_xp
        user['player_level'] += 1
        g_reward = config.LEVEL_UP_REWARDS['gold'] * user['player_level']
        d_reward = config.LEVEL_UP_REWARDS['diamond']
        user['gold'] += g_reward
        user['diamond'] += d_reward
        
        bot.send_message(chat_id, f"🎉 **LEVEL UP!**\nLevel {user['player_level']}!\n💰 +{g_reward}G | 💎 +{d_reward} Diamond", parse_mode="Markdown")
        
        # Check Referral Rewards
        new_level = user['player_level']
        referrer_id = user.get('referrer_id')
        
        if referrer_id and hasattr(config, 'REFERRAL_MILESTONES') and new_level in config.REFERRAL_MILESTONES:
            reward = config.REFERRAL_MILESTONES[new_level]
            ref_user = database.get_user(referrer_id) 
            
            ref_user['gold'] += reward['gold']
            ref_user['diamond'] += reward['diamond']
            
            try:
                bot.send_message(
                    referrer_id,
                    f"🤝 **Referral Bonus!**\n\n"
                    f"Your friend (ID: {user_id}) reached Level {new_level}!\n"
                    f"🎁 You received:\n"
                    f"💰 {reward['gold']} Gold\n"
                    f"💎 {reward['diamond']} Diamonds"
                )
            except:
                pass 

def generate_bar(current, max_val):
    if max_val <= 0: return "░" * 10
    percent = min(1.0, current / max_val)
    filled = int(10 * percent)
    return "█" * filled + "░" * (10 - filled)

# ===========================
# 📊 BEAST STATS & LEVEL UP
# ===========================

def show_beast_stats(message, bot):
    # Parse command: /stats Fire Slime
    try:
        query = message.text.split(maxsplit=1)[1].lower()
    except IndexError:
        bot.reply_to(message, "⚠️ Usage: `/stats <beast name>`\nExample: `/stats Fire Slime`", parse_mode="Markdown")
        return

    user = database.get_user(message.from_user.id)
    target_beast = None
    target_idx = -1

    # Search in Party
    for i, beast in enumerate(user['party']):
        if query in beast['name'].lower():
            target_beast = beast
            target_idx = i
            break
    
    if not target_beast:
        bot.reply_to(message, f"❌ Beast '{query}' not found in your party.")
        return

    render_stats_message(message.chat.id, bot, target_beast, target_idx)

def render_stats_message(chat_id, bot, beast, idx, message_id=None):
    stats_conf = config.RARITY_CONFIG.get(beast['rarity'], {})
    color = stats_conf.get('color', '⚪')
    
    # Safely get stats
    b_stats = beast.get('stats', {})
    atk = b_stats.get('atk', 'N/A')
    dfn = b_stats.get('def', 'N/A')
    spd = b_stats.get('spd', 'N/A')
    
    # Format Moves with Unlock Levels
    moves_text = ""
    if 'moves_data' in beast:
        for m in beast['moves_data']:
            req_lvl = m.get('unlock_level', 1)
            unlocked = "✅" if beast['level'] >= req_lvl else f"🔒 (Lv.{req_lvl})"
            moves_text += f"\n  ▫️ {m['name']} [Pwr: {m.get('power', 40)} | Acc: {m.get('accuracy', 100)}%] {unlocked}"
    else:
        moves_text = "\n  ▫️ " + ", ".join(beast.get('moves', ["Hit"]))
    
    text = (
        f"📊 **STATS: {beast['name']}**\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🆙 **Level:** {beast['level']} / 50\n"
        f"🧬 **Rarity:** {beast['rarity']} {color}\n"
        f"✨ **Element:** {beast['element']}\n"
        f"❤️ **HP:** {int(beast['curr_hp'])} / {int(beast['max_hp'])}\n"
        f"⚔️ **Attack:** {atk} | 🛡️ **Defense:** {dfn} | ⚡ **Speed:** {spd}\n"
        f"🎯 **Moves:** {moves_text}\n"
    )
    
    markup = InlineKeyboardMarkup()
    if beast['level'] < 50:
        markup.add(InlineKeyboardButton("🧪 Use Potion (Level Up)", callback_data=f"stats_potion_{idx}"))
    else:
        markup.add(InlineKeyboardButton("⭐ MAX LEVEL REACHED ⭐", callback_data="ignore"))
    
    if message_id:
        bot.edit_message_text(text, chat_id, message_id, reply_markup=markup, parse_mode="Markdown")
    else:
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode="Markdown")

def open_potion_menu(call, bot):
    # Data: stats_potion_{party_index}
    idx = int(call.data.split("_")[2])
    user = database.get_user(call.from_user.id)
    beast = user['party'][idx]
    
    if beast['level'] >= 50:
        bot.answer_callback_query(call.id, "❌ This beast is already Max Level (50)!", show_alert=True)
        return
    
    # Check for potions
    potions = []
    for k, v in user['inventory'].items():
        if config.ITEMS.get(k, {}).get('type') == 'potion' and v > 0:
            potions.append(k)
            
    if not potions:
        bot.answer_callback_query(call.id, "❌ No XP Potions in bag!", show_alert=True)
        return

    text = f"🧪 **Select Potion for {beast['name']}**\n(Current Lv.{beast['level']})"
    markup = InlineKeyboardMarkup()
    
    for p_key in potions:
        p_data = config.ITEMS[p_key]
        count = user['inventory'][p_key]
        # Callback: applypot_{item_key}_{party_index}
        markup.add(InlineKeyboardButton(f"{p_data['name']} (x{count})", callback_data=f"applypot_{p_key}_{idx}"))
        
    markup.add(InlineKeyboardButton("🔙 Cancel", callback_data=f"stats_back_{idx}"))
    
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def apply_potion_to_beast(call, bot):
    # Data: applypot_{item_key}_{party_index}
    parts = call.data.split("_")
    idx = int(parts[-1])
    item_key = "_".join(parts[1:-1]) 
    
    user = database.get_user(call.from_user.id)
    
    if user['inventory'].get(item_key, 0) <= 0:
        bot.answer_callback_query(call.id, "Item not found!")
        return 

    beast = user['party'][idx]
    
    if beast['level'] >= 50:
        bot.answer_callback_query(call.id, "❌ Beast is already Max Level!", show_alert=True)
        return

    # Deduct Potion
    user['inventory'][item_key] -= 1
    if user['inventory'][item_key] == 0: del user['inventory'][item_key]
    
    # Calculate Levels
    xp_amount = config.ITEMS[item_key]['xp']
    levels = max(1, xp_amount // 100)
    
    old_lvl = beast['level']
    beast['level'] += levels
    
    # 🔴 MAX LEVEL CAP CHECK
    if beast['level'] > 50:
        beast['level'] = 50
        levels = 50 - old_lvl
        
    # Apply Stat Growths
    if 'stats' in beast:
        beast['stats']['atk'] += (levels * 2)
        beast['stats']['def'] += (levels * 2)
        beast['stats']['spd'] += (levels * 2)
        
    beast['max_hp'] += (levels * 5)
    beast['curr_hp'] = beast['max_hp'] # Full Heal on Lvl Up
    
    bot.answer_callback_query(call.id, f"✅ +{levels} Levels! Reached Lv.{beast['level']}")
    
    # Re-render stats page immediately
    render_stats_message(call.message.chat.id, bot, beast, idx, call.message.message_id)

def use_item_menu(call, bot, item_key):
    """Fallback handler for opening potion menu via the /bag command."""
    user = database.get_user(call.from_user.id)
    
    item_name = config.ITEMS.get(item_key, {}).get('name', 'Item')
    text = f"🧪 **Select a beast to use {item_name}:**"
    
    markup = InlineKeyboardMarkup()
    for i, p in enumerate(user['party']):
        markup.add(InlineKeyboardButton(f"{p['name']} (Lv.{p['level']})", callback_data=f"applypot_{item_key}_{i}"))
        
    markup.add(InlineKeyboardButton("🔙 Cancel", callback_data="open_bag_menu"))
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
