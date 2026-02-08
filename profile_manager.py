from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

# ===========================
# 👤 PROFILE COMMAND
# ===========================

def show_profile(message, bot):
    user = database.get_user(message.from_user.id)
    lvl = user['player_level']
    xp = user['player_xp']
    req_xp = lvl * config.PLAYER_XP_MULTIPLIER
    
    # Determine Rank Name
    rank_name = "Novice"
    for r_lvl, r_name in sorted(config.RANKS.items()):
        if lvl >= r_lvl:
            rank_name = r_name
            
    # Progress Bar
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
    """Adds XP and handles Level Up logic"""
    user = database.get_user(user_id)
    user['player_xp'] += amount
    
    req_xp = user['player_level'] * config.PLAYER_XP_MULTIPLIER
    
    if user['player_xp'] >= req_xp:
        # LEVEL UP!
        user['player_xp'] -= req_xp
        user['player_level'] += 1
        
        # Give Rewards
        g_reward = config.LEVEL_UP_REWARDS['gold'] * user['player_level']
        d_reward = config.LEVEL_UP_REWARDS['diamond']
        
        user['gold'] += g_reward
        user['diamond'] += d_reward
        
        bot.send_message(
            chat_id,
            f"🎉 **LEVEL UP!**\n\n"
            f"You reached **Level {user['player_level']}**!\n"
            f"💰 +{g_reward} Gold\n"
            f"💎 +{d_reward} Diamond",
            parse_mode="Markdown"
        )

def generate_bar(current, max_val):
    percent = current / max_val
    filled = int(10 * percent)
    return "█" * filled + "░" * (10 - filled)

# ===========================
# 🧪 POTION USAGE
# ===========================

def use_item_menu(call, bot, item_key):
    # Ask which beast to use it on
    user = database.get_user(call.from_user.id)
    
    if user['inventory'].get(item_key, 0) <= 0:
        bot.answer_callback_query(call.id, "You don't have this item!")
        return

    markup = InlineKeyboardMarkup()
    for i, p in enumerate(user['party']):
        markup.add(InlineKeyboardButton(f"{p['name']} (Lv.{p['level']})", callback_data=f"apply_{item_key}_{i}"))
    
    markup.add(InlineKeyboardButton("❌ Cancel", callback_data="close_bag"))
    
    bot.edit_message_text(f"Select a beast to use **{config.ITEMS[item_key]['name']}**:", call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def apply_potion(call, bot):
    # Data: apply_{item_key}_{party_index}
    data = call.data.split("_")
    item_key = f"{data[1]}_{data[2]}" # Reconstruct item name like xp_potion_s
    party_idx = int(data[3])
    
    user = database.get_user(call.from_user.id)
    
    if user['inventory'].get(item_key, 0) <= 0:
        return

    # Deduct Item
    user['inventory'][item_key] -= 1
    if user['inventory'][item_key] == 0: del user['inventory'][item_key]
    
    # Apply Effect
    beast = user['party'][party_idx]
    xp_gain = config.ITEMS[item_key]['xp']
    
    # Simple Leveling logic for Beast (Level * 50 XP needed)
    # We can just increment level directly for simplicity or add a beast_xp field.
    # For now, let's say 100 XP = 1 Level to keep it compatible with existing DB
    
    levels_gained = xp_gain // 100
    if levels_gained < 1: levels_gained = 1 # Minimum 1 level per potion? Or implement beast XP later.
    
    beast['level'] += levels_gained
    beast['max_hp'] += (levels_gained * 5)
    beast['curr_hp'] = beast['max_hp'] # Heal on level up
    
    bot.edit_message_text(
        f"🧪 Used **{config.ITEMS[item_key]['name']}**!\n"
        f"🆙 **{beast['name']}** grew to Level {beast['level']}!\n"
        f"❤️ Max HP increased to {beast['max_hp']}.",
        call.message.chat.id, call.message.message_id,
        parse_mode="Markdown"
  )
  
