import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database

# ==========================================
# 1. HELPER: UI GENERATOR
# ==========================================
def render_party_ui(user_data):
    """
    Creates the text and buttons for the party dashboard.
    """
    party = user_data.get('party', [])
    
    # We use simple text for the dashboard to avoid Markdown crashes
    text = "👥 ACTIVE PARTY\n\n"
    markup = InlineKeyboardMarkup()
    
    if not party:
        text += "(Your party is empty)"
    else:
        for i, p in enumerate(party):
            name = p.get('name', 'Unknown')
            lvl = p.get('level', 1)
            curr = int(p.get('curr_hp', 0))
            max_hp = int(p.get('max_hp', 100))
            
            text += f"{i+1}. {name} (Lv.{lvl}) - {curr}/{max_hp} HP\n"
            markup.add(InlineKeyboardButton(f"❌ Remove: {name}", callback_data=f"party_remove_{i}"))
    
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
        
    return text, markup


# ==========================================
# 2. COMMAND FUNCTIONS
# ==========================================

def manage_party(message, bot):
    try:
        user_id = message.from_user.id
        user_data = database.get_user(user_id)
        text, markup = render_party_ui(user_data)
        bot.send_message(message.chat.id, text, reply_markup=markup)
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ Error: {str(e)}")

def show_beasts(message, bot):
    try:
        user_id = message.from_user.id
        user_data = database.get_user(user_id)
        box = user_data.get('box', [])

        if not box:
            bot.reply_to(message, "📦 **Storage is empty.**", parse_mode="Markdown")
            return

        text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
        for i, p in enumerate(box):
            text += f"▪️ {i+1}. {p.get('name', 'Unknown')} (Lv.{p.get('level', 1)})\n"

        bot.send_message(message.chat.id, text)
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ Error: {str(e)}")


# ==========================================
# 3. CALLBACK HANDLER
# ==========================================

def handle_callback(call, bot):
    bot.answer_callback_query(call.id)
    
    try:
        user_id = call.from_user.id
        user_data = database.get_user(user_id)
        action = call.data
        
        # --- LOGIC: REMOVE ---
        if action.startswith("party_remove_"):
            idx = int(action.split("_")[2])
            
            if idx < len(user_data['party']):
                removed = user_data['party'].pop(idx)
                removed['curr_hp'] = removed.get('max_hp', 100) # Heal
                user_data['box'].append(removed)
                
                # Save
                database.save_user(user_id, user_data)
                
                # 1. Update Dashboard
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                
                # 2. Send Confirmation Message (NEW)
                bot.send_message(call.message.chat.id, f"✅ **{removed['name']}** moved to Storage.", parse_mode="Markdown")
            
            else:
                # Refresh if stale
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: SHOW STORAGE ---
        elif action == "party_add_menu":
            box = user_data.get('box', [])
            if not box:
                bot.answer_callback_query(call.id, "⚠️ Storage is empty!", show_alert=True)
                return

            text = "📦 **STORAGE** (Select to Add)\n\n"
            markup = InlineKeyboardMarkup()
            for i, p in enumerate(box):
                name = p.get('name', 'Unknown')
                markup.add(InlineKeyboardButton(f"📥 {name}", callback_data=f"party_do_add_{i}"))
            
            markup.add(InlineKeyboardButton("🔙 Back to Party", callback_data="party_back"))
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: CONFIRM ADD ---
        elif action.startswith("party_do_add_"):
            idx = int(action.split("_")[3])
            
            if idx < len(user_data['box']):
                if len(user_data['party']) < 3:
                    added = user_data['box'].pop(idx)
                    user_data['party'].append(added)
                    
                    database.save_user(user_id, user_data)
                    
                    # 1. Update Dashboard
                    text, markup = render_party_ui(user_data)
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                    
                    # 2. Send Confirmation Message (NEW)
                    bot.send_message(call.message.chat.id, f"✅ **{added['name']}** joined the party!", parse_mode="Markdown")
                else:
                    bot.answer_callback_query(call.id, "⚠️ Party is full!", show_alert=True)
            else:
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: BACK ---
        elif action == "party_back":
            text, markup = render_party_ui(user_data)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

    except Exception as e:
        print(f"Error: {e}")
