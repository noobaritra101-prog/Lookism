from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database
import config

# ===========================
# 🟢 ENTRY POINT (Welcome)
# ===========================

def open_shop(message, bot):
    text = (
        "Welcome to the Market 💹!\n"
        "🌐 Browse freely and purchase whatever you need."
    )
    
    markup = InlineKeyboardMarkup()
    markup.row(InlineKeyboardButton("🌐 Browse Now", callback_data="shop_browse"))
    markup.row(InlineKeyboardButton("Leave market ↩️", callback_data="shop_close"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# ===========================
# 🔄 SHOP CALLBACK ROUTER
# ===========================

def handle_shop_callback(call, bot):
    action = call.data
    user_id = call.from_user.id
    user_data = database.get_user(user_id)

    # 1. CLOSE / LEAVE
    if action == "shop_close":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        return

    # 2. BROWSE LIST
    if action == "shop_browse":
        text = (
            "Market Open 📭!\n"
            "Feel free to buy anything you like.\n\n"
            f"💰 **Your Gold:** `{user_data['gold']} G`"
        )
        markup = InlineKeyboardMarkup()
        
        # Grid Layout (2 per row)
        row = []
        for k, v in config.ORBS.items():
            # Button Text: "Basic Orb (200G)"
            btn_text = f"{v['name']} ({v['price']}G)"
            # Action: Select item to set quantity
            row.append(InlineKeyboardButton(btn_text, callback_data=f"shop_select_{k}"))
            
            if len(row) == 2:
                markup.row(*row)
                row = []
        if row: markup.row(*row)
        
        markup.row(InlineKeyboardButton("Leave market ↩️", callback_data="shop_close"))
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
        return

    # 3. SELECT QUANTITY SCREEN
    if action.startswith("shop_select_"):
        item_key = action.replace("shop_select_", "")
        # Default quantity is 1
        render_quantity_screen(call, bot, item_key, 1)
        return

    # 4. UPDATE QUANTITY (+ / -)
    if action.startswith("shop_update_"):
        # Format: shop_update_{item}_{new_qty}
        parts = action.split("_")
        item_key = parts[2] # Since "shop" is 0, "update" is 1
        # Handle item names with underscores (e.g., basic_orb)
        # We need to rejoin if the item name was split, but we used split("_")
        # Safer parsing:
        data_parts = action.replace("shop_update_", "").split("_")
        qty = int(data_parts[-1])
        item_key = "_".join(data_parts[:-1])
        
        render_quantity_screen(call, bot, item_key, qty)
        return

    # 5. CONFIRM PURCHASE
    if action.startswith("shop_buy_"):
        # Format: shop_buy_{item}_{qty}
        data_parts = action.replace("shop_buy_", "").split("_")
        qty = int(data_parts[-1])
        item_key = "_".join(data_parts[:-1])
        
        process_purchase(call, bot, user_data, item_key, qty)
        return

    # 6. BACK TO LIST
    if action == "shop_back_list":
        # Just re-trigger browse
        call.data = "shop_browse"
        handle_shop_callback(call, bot)
        return

# ===========================
# 🧮 LOGIC HELPERS
# ===========================

def render_quantity_screen(call, bot, item_key, qty):
    if qty < 1: qty = 1
    
    item = config.ORBS[item_key]
    total_price = item['price'] * qty
    
    text = (
        f"⚖️ **Select Quantity**\n\n"
        f"📦 **Item:** {item['name']}\n"
        f"💰 **Unit Price:** {item['price']} G\n"
        f"🔢 **Quantity:** {qty}\n"
        f"💵 **Total Cost:** `{total_price} G`"
    )
    
    markup = InlineKeyboardMarkup()
    
    # Quantity Controls
    # [ -1 ] [ QTY ] [ +1 ]
    markup.row(
        InlineKeyboardButton("➖ 1", callback_data=f"shop_update_{item_key}_{qty-1}"),
        InlineKeyboardButton(f"📦 {qty}", callback_data="ignore"),
        InlineKeyboardButton("➕ 1", callback_data=f"shop_update_{item_key}_{qty+1}")
    )
    # [ -10 ] [ +10 ]
    markup.row(
        InlineKeyboardButton("➖ 10", callback_data=f"shop_update_{item_key}_{qty-10}"),
        InlineKeyboardButton("➕ 10", callback_data=f"shop_update_{item_key}_{qty+10}")
    )
    
    # [ Buy ]
    markup.row(InlineKeyboardButton(f"✅ Buy for {total_price} G", callback_data=f"shop_buy_{item_key}_{qty}"))
    
    # [ Back ]
    markup.row(InlineKeyboardButton("↩️ Back to List", callback_data="shop_back_list"))
    
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def process_purchase(call, bot, user_data, item_key, qty):
    item = config.ORBS[item_key]
    total_cost = item['price'] * qty
    
    if user_data['gold'] >= total_cost:
        # Deduct Gold
        user_data['gold'] -= total_cost
        # Add Item
        user_data['inventory'][item_key] = user_data['inventory'].get(item_key, 0) + qty
        
        # Receipt Message
        text = (
            "💱 **Purchase Confirmed!**\n\n"
            f"Item: {item['name']}\n"
            f"Quantity: {qty}\n"
            f"Cost: {total_cost} G\n\n"
            "Thank you for your purchase!"
        )
        
        # Button to go back or close
        markup = InlineKeyboardMarkup()
        markup.row(InlineKeyboardButton("🌐 Continue Shopping", callback_data="shop_browse"))
        markup.row(InlineKeyboardButton("Close", callback_data="shop_close"))
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
    else:
        bot.answer_callback_query(call.id, f"❌ Not enough gold! Need {total_cost - user_data['gold']} more.", show_alert=True)

# ===========================
# 🎒 INVENTORY (Keep existing)
# ===========================

def open_bag(message, bot):
    user_data = database.get_user(message.from_user.id)
    text = "🎒 **INVENTORY**\n"
    for k, v in user_data.get('inventory', {}).items():
        if v > 0:
            name = config.ORBS.get(k, {'name': k})['name']
            text += f"▪️ {name}: x{v}\n"
    text += f"\n💰 Gold: {user_data['gold']}"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")
        
