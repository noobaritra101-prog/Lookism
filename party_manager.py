from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database

def manage_party(message, bot):
    user_data = database.get_user(message.from_user.id)
    party = user_data['party']
    text = "👥 **ACTIVE PARTY**\n"
    markup = InlineKeyboardMarkup()
    for i, p in enumerate(party):
        text += f"{i+1}. {p['name']} (Lv.{p['level']}) - {int(p['curr_hp'])}/{int(p['max_hp'])} HP\n"
        markup.add(InlineKeyboardButton(f"❌ Remove: {p['name']}", callback_data=f"party_remove_{i}"))
    
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
    
    bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode="Markdown")

def show_beasts(message, bot):
    user_data = database.get_user(message.from_user.id)
    box = user_data['box']
    
    if not box:
        bot.reply_to(message, "📦 **Storage is empty.**\nUse /hunt to catch monsters!")
        return

    text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
    for i, p in enumerate(box):
        text += f"▪️ {i+1}. **{p['name']}** [{p['rarity']}] - Lv.{p['level']}\n"
        
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

def handle_callback(call, bot):
    user_data = database.get_user(call.from_user.id)
    action = call.data

    if action.startswith("party_remove_"):
        idx = int(action.split("_")[2])
        if idx < len(user_data['party']) and len(user_data['party']) > 1:
            removed = user_data['party'].pop(idx)
            removed['curr_hp'] = removed['max_hp'] # Heal when moved to box
            user_data['box'].append(removed)
            bot.send_message(call.message.chat.id, f"✅ {removed['name']} moved to Storage.")
            bot.delete_message(call.message.chat.id, call.message.message_id)
        elif len(user_data['party']) <= 1:
            bot.answer_callback_query(call.id, "Cannot remove the last beast!", show_alert=True)

    elif action == "party_add_menu":
        if not user_data['box']: 
            bot.answer_callback_query(call.id, "Storage empty!")
            return
        markup = InlineKeyboardMarkup()
        for i, p in enumerate(user_data['box']):
            markup.add(InlineKeyboardButton(f"➕ {p['name']}", callback_data=f"party_do_add_{i}"))
        bot.edit_message_text("Select to add:", call.message.chat.id, call.message.message_id, reply_markup=markup)

    elif action.startswith("party_do_add_"):
        idx = int(action.split("_")[3])
        if len(user_data['party']) < 3 and idx < len(user_data['box']):
            added = user_data['box'].pop(idx)
            user_data['party'].append(added)
            bot.send_message(call.message.chat.id, f"✅ {added['name']} added to party.")
            bot.delete_message(call.message.chat.id, call.message.message_id)
