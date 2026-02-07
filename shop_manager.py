from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

def open_shop(message, bot):
    user_data = database.get_user(message.from_user.id)
    text = f"🛒 **SHOP**\nGold: {user_data['gold']} G\n\nTap to buy:"
    markup = InlineKeyboardMarkup()
    for k, v in config.ORBS.items():
        markup.add(InlineKeyboardButton(f"{v['name']} - {v['price']}G", callback_data=f"buy_{k}"))
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

def open_bag(message, bot):
    user_data = database.get_user(message.from_user.id)
    text = "🎒 **INVENTORY**\n"
    for k, v in user_data.get('inventory', {}).items():
        if v > 0:
            name = config.ORBS.get(k, {'name': k})['name']
            text += f"▪️ {name}: x{v}\n"
    text += f"\n💰 Gold: {user_data['gold']}"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

def handle_buy_callback(call, bot):
    user_data = database.get_user(call.from_user.id)
    item = call.data.replace("buy_", "")
    
    if item in config.ORBS:
        price = config.ORBS[item]['price']
        if user_data['gold'] >= price:
            user_data['gold'] -= price
            user_data['inventory'][item] = user_data['inventory'].get(item, 0) + 1
            bot.answer_callback_query(call.id, f"Bought {config.ORBS[item]['name']}!")
            
            # Refresh Shop UI
            markup = InlineKeyboardMarkup()
            for k, v in config.ORBS.items():
                markup.add(InlineKeyboardButton(f"{v['name']} - {v['price']}G", callback_data=f"buy_{k}"))
            bot.edit_message_text(f"🛒 **SHOP**\nGold: {user_data['gold']} G\n\nTap to buy:", call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
        else:
            bot.answer_callback_query(call.id, "Not enough gold!", show_alert=True)
