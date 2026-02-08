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
    markup.row(InlineKeyboardButton("🔮 Browse Orbs", callback_data="shop_cat_orbs"))
    markup.row(InlineKeyboardButton("🧪 Browse Potions", callback_data="shop_cat_potions"))
    markup.row(InlineKeyboardButton("Leave market ↩️", callback_data="shop_close"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# ===========================
# 🔄 SHOP CALLBACK ROUTER
# ===========================

def handle_shop_callback(call, bot):
    action = call.data
    user_id = call.from_user.id
    user_data = database.get_user(user_id)

    # 1. CLOSE
    if action == "shop_close":
        bot.delete_message(call.message.chat.id, call.message.message_id)
        return

    # 2. HOME (Categories)
    if action == "shop_home":
        text = "Welcome to the Market 💹!\n🌐 Browse freely and purchase whatever you need."
        markup = InlineKeyboardMarkup()
        markup.row(InlineKeyboardButton("🔮 Browse Orbs", callback_data="shop_cat_orbs"))
        markup.row(InlineKeyboardButton("🧪 Browse Potions", callback_data="shop_cat_potions"))
        markup.row(InlineKeyboardButton("Leave market ↩️", callback_data="shop_close"))
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
        return

    # 3. BROWSE CATEGORY
    if action.startswith("shop_cat_"):
        cat_type = action.replace("shop_cat_", "")
        
        # Select Dictionary based on category
        if cat_type == "orbs":
            items_dict = config.ORBS
            cat_name = "🔮 Orbs"
        else:
            items_dict = config.POTIONS
            cat_name = "🧪 Potions"

        render_category_screen(call, bot, user_data, items_dict, cat_name)
        return

    # 4. SELECT QUANTITY
    if action.startswith("shop_select_"):
        item_key = action.replace("shop_select_", "")
        render_quantity_screen(call, bot, item_key, 1)
        return

    # 5. UPDATE QUANTITY (+ / -)
    if action.startswith("shop_update_"):
        # Format: shop_update_{item_key}_{qty}
        # Since item keys might have underscores, we split carefully
        parts = action.replace("shop_update_", "").split("_")
        qty = int(parts[-1])
        item_key = "_".join(parts[:-1])
        
        render_quantity_screen(call, bot, item_key, qty)
        return

    # 6. BUY
    if action.startswith("shop_buy_"):
        parts = action.replace("shop_buy_", "").split("_")
        qty = int(parts[-1])
        item_key = "_".join(parts[:-1])
        
        process_purchase(call, bot, user_data, item_key, qty)
        return

# ===========================
# 🖼️ UI RENDERERS
# ===========================

def render_category_screen(call, bot, user_data, items_dict, cat_name):
    # 1. Build the Text List (Name - Price)
    item_list_text = ""
    for k, v in items_dict.items():
        currency_icon = "💎" if v['currency'] == 'diamond' else "G"
        item_list_text += f"▫️ {v['name']} - {v['price']} {currency_icon}\n"
    
    text = (
        f"Market Open 📭 - {cat_name}\n"
        "Feel free to buy anything you like.\n\n"
        f"💰 **Gold:** `{user_data['gold']} G`\n"
        f"💎 **Diamonds:** `{user_data['diamond']}`\n\n"
        "**List of items:**\n"
        f"{item_list_text}"
    )
    
    # 2. Build Buttons (Name Only)
    markup = InlineKeyboardMarkup()
    row = []
    for k, v in items_dict.items():
        row.append(InlineKeyboardButton(v['name'], callback_data=f"shop_select_{k}"))
        if len(row) == 2:
            markup.row(*row)
            row = []
    if row: markup.row(*row)
    
    markup.row(InlineKeyboardButton("↩️ Back to Categories", callback_data="shop_home"))
    
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

def render_quantity_screen(call, bot, item_key, qty):
    if qty < 1: qty = 1
    
    item = config.ITEMS[item_key]
    total_price = item['price'] * qty
    currency = item['currency']
    currency_icon = "💎" if currency == 'diamond' else "G"
    
    text = (
        f"⚖️ **Select Quantity**\n\n"
        f"📦 **Item:** {item['name']}\n"
        f"💰 **Unit Price:** {item['price']} {currency_icon}\n"
        f"🔢 **Quantity:** {qty}\n"
        f"💵 **Total Cost:** `{total_price} {currency_icon}`"
    )
    
    markup = InlineKeyboardMarkup()
    
    # Controls: [ -1 ] [ QTY ] [ +1 ]
    markup.row(
        InlineKeyboardButton("➖ 1", callback_data=f"shop_update_{item_key}_{qty-1}"),
        InlineKeyboardButton(f"📦 {qty}", callback_data="ignore"),
        InlineKeyboardButton("➕ 1", callback_data=f"shop_update_{item_key}_{qty+1}")
    )
    # Controls: [ -10 ] [ +10 ]
    markup.row(
        InlineKeyboardButton("➖ 10", callback_data=f"shop_update_{item_key}_{qty-10}"),
        InlineKeyboardButton("➕ 10", callback_data=f"shop_update_{item_key}_{qty+10}")
    )
    
    # Actions
    markup.row(InlineKeyboardButton(f"✅ Buy for {total_price} {currency_icon}", callback_data=f"shop_buy_{item_key}_{qty}"))
    markup.row(InlineKeyboardButton("↩️ Cancel", callback_data="shop_home"))
    
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")

# ===========================
# 💳 PURCHASE LOGIC
# ===========================

def process_purchase(call, bot, user_data, item_key, qty):
    item = config.ITEMS[item_key]
    total_cost = item['price'] * qty
    currency = item['currency'] # 'gold' or 'diamond'
    
    # Check Balance
    balance = user_data['diamond'] if currency == 'diamond' else user_data['gold']
    currency_name = "Diamonds" if currency == 'diamond' else "Gold"
    currency_icon = "💎" if currency == 'diamond' else "G"
    
    if balance >= total_cost:
        # Deduct
        if currency == 'diamond':
            user_data['diamond'] -= total_cost
        else:
            user_data['gold'] -= total_cost
            
        # Add to Inventory
        user_data['inventory'][item_key] = user_data['inventory'].get(item_key, 0) + qty
        
        # Receipt UI
        text = (
            "💱 **Purchase Confirmed!**\n\n"
            f"Item: {item['name']}\n"
            f"Quantity: {qty}\n"
            f"Cost: {total_cost} {currency_icon}\n\n"
            "Thank you for your purchase!"
        )
        
        markup = InlineKeyboardMarkup()
        markup.row(InlineKeyboardButton("🌐 Continue Shopping", callback_data="shop_home"))
        markup.row(InlineKeyboardButton("Close", callback_data="shop_close"))
        
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup, parse_mode="Markdown")
        
    else:
        bot.answer_callback_query(call.id, f"❌ Not enough {currency_name}! Need {total_cost - balance} more.", show_alert=True)

# ===========================
# 🎒 BAG / INVENTORY
# ===========================

def open_bag(message, bot):
    user_data = database.get_user(message.from_user.id)
    inventory = user_data.get('inventory', {})
    
    # Filter non-zero items
    items_list = []
    for k, v in inventory.items():
        if v > 0:
            # Look up name in config.ITEMS
            item_info = config.ITEMS.get(k, {'name': k, 'type': 'misc'})
            items_list.append(f"▪️ {item_info['name']}: `x{v}`")
            
    if not items_list:
        content = "_Your bag is empty..._"
    else:
        content = "\n".join(items_list)
    
    text = (
        f"━━━━━━━━━━━━━━━━━━\n"
        f"        🎒 **INVENTORY**\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"{content}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"💰 Gold: `{user_data['gold']}`\n"
        f"💎 Diamonds: `{user_data['diamond']}`"
    )
    
    # If using /bag, we can offer a button to go to Shop
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🛒 Go to Shop", callback_data="shop_home"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")
