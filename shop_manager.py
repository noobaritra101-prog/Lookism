from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

# ===========================
# 🛒 SHOP UI
# ===========================

def open_shop(message, bot):
    user_data = database.get_user(message.from_user.id)
    
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"        🛒 **ITEM SHOP**\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 **Your Gold:** `{user_data['gold']} G`\n\n"
        f"📦 **Available Items:**"
    )
    
    markup = InlineKeyboardMarkup()
    row = [] # Temp list to store buttons for grid layout
    
    for k, v in config.ORBS.items():
        btn_text = f"{v['name']} ({v['price']}G)"
        callback = f"buy_{k}"
        
        # Add to row
        row.append(InlineKeyboardButton(btn_text, callback_data=callback))
        
        # If row has 2 buttons, add it to markup and reset row
        if len(row) == 2:
            markup.row(*row)
            row = []
            
    # Add any leftover button
    if row:
        markup.row(*row)
        
    markup.add(InlineKeyboardButton("❌ Close Shop", callback_data="close_shop"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

# ===========================
# 🎒 INVENTORY UI
# ===========================

def open_bag(message, bot):
    user_data = database.get_user(message.from_user.id)
    inventory = user_data.get('inventory', {})
    
    # Filter only items that have > 0 quantity
    items = [f"▫️ **{config.ORBS.get(k, {'name': k})['name']}**: `x{v}`" for k, v in inventory.items() if v > 0]
    
    if not items:
        item_text = "_Your bag is empty..._"
    else:
        item_text = "\n".join(items)
    
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"        🎒 **INVENTORY**\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"{item_text}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 **Gold:** `{user_data['gold']} G`"
    )
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# ===========================
# ⚡ BUY LOGIC
# ===========================

def handle_buy_callback(call, bot):
    user_data = database.get_user(call.from_user.id)
    
    if call.data == "close_shop":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        return

    item = call.data.replace("buy_", "")
    
    if item in config.ORBS:
        price = config.ORBS[item]['price']
        
        if user_data['gold'] >= price:
            # Transaction
            user_data['gold'] -= price
            user_data['inventory'][item] = user_data['inventory'].get(item, 0) + 1
            
            # Feedback
            bot.answer_callback_query(call.id, f"✅ Bought {config.ORBS[item]['name']}!")
            
            # Refresh UI (Update Gold Count)
            text = (
                f"━━━━━━━━━━━━━━━━━━\n"
                f"        🛒 **ITEM SHOP**\n"
                f"━━━━━━━━━━━━━━━━━━\n\n"
                f"💰 **Your Gold:** `{user_data['gold']} G`\n\n"
                f"📦 **Available Items:**"
            )
            
            # Rebuild Markup (Same Grid Logic)
            markup = InlineKeyboardMarkup()
            row = []
            for k, v in config.ORBS.items():
                row.append(InlineKeyboardButton(f"{v['name']} ({v['price']}G)", callback_data=f"buy_{k}"))
                if len(row) == 2:
                    markup.row(*row)
                    row = []
            if row: markup.row(*row)
            markup.add(InlineKeyboardButton("❌ Close Shop", callback_data="close_shop"))

            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
            
        else:
            bot.answer_callback_query(call.id, f"❌ Need {price - user_data['gold']} more Gold!", show_alert=True)
