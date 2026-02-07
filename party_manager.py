import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database

# ==========================================
# 1. HELPER: UI GENERATOR
# ==========================================
def render_party_ui(user_data):
    """
    Creates the text and buttons for the party dashboard.
    Returns: (text, markup)
    """
    party = user_data.get('party', [])
    
    # Header
    text = "👥 **ACTIVE PARTY**\n\n"
    markup = InlineKeyboardMarkup()
    
    # List Current Members
    if not party:
        text += "_(Your party is empty)_"
    else:
        for i, p in enumerate(party):
            # Simple formatting to avoid Markdown crashes
            text += f"{i+1}. {p['name']} (Lv.{p['level']}) - {int(p['curr_hp'])}/{int(p['max_hp'])} HP\n"
            markup.add(InlineKeyboardButton(f"❌ Remove: {p['name']}", callback_data=f"party_remove_{i}"))
    
    # Show "Add" button only if there is space (< 3)
    if len(party) < 3:
        markup.add(InlineKeyboardButton("➕ Add from Storage", callback_data="party_add_menu"))
        
    return text, markup


# ==========================================
# 2. COMMAND FUNCTIONS (Called by main.py)
# ==========================================

def manage_party(message, bot):
    """
    Triggered by /myparty in main.py
    """
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    
    text, markup = render_party_ui(user_data)
    bot.send_message(message.chat.id, text, reply_markup=markup)


def show_beasts(message, bot):
    """
    Triggered by /mybeast in main.py
    Shows a simple list of what is in storage.
    """
    user_id = message.from_user.id
    user_data = database.get_user(user_id)
    box = user_data.get('box', [])

    if not box:
        bot.reply_to(message, "📦 **Storage is empty.**\nUse /hunt to catch monsters!")
        return

    text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
    for i, p in enumerate(box):
        text += f"▪️ {i+1}. **{p['name']}** [{p.get('rarity', 'Common')}] - Lv.{p['level']}\n"

    bot.send_message(message.chat.id, text, parse_mode="Markdown")


# ==========================================
# 3. CALLBACK HANDLER (Called by main.py)
# ==========================================

def handle_callback(call, bot):
    """
    Triggered by callback_router in main.py
    """
    # 1. Stop loading animation
    bot.answer_callback_query(call.id)
    
    try:
        user_id = call.from_user.id
        user_data = database.get_user(user_id)
        action = call.data
        
        # --- LOGIC: REMOVE MEMBER ---
        if action.startswith("party_remove_"):
            idx = int(action.split("_")[2])
            
            # Valid Index Check
            if idx < len(user_data['party']):
                if len(user_data['party']) > 0:
                    removed = user_data['party'].pop(idx)
                    
                    # Heal fully when moving to box
                    removed['curr_hp'] = removed['max_hp'] 
                    
                    user_data['box'].append(removed)
                    
                    # SAVE
                    database.save_user(user_id, user_data)
                    
                    # Update UI
                    text, markup = render_party_ui(user_data)
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                    
                    # Toast
                    bot.answer_callback_query(call.id, f"✅ {removed['name']} moved to Storage!")
                else:
                    bot.answer_callback_query(call.id, "⚠️ Party is already empty!", show_alert=True)

        # --- LOGIC: SHOW STORAGE MENU ---
        elif action == "party_add_menu":
            box = user_data.get('box', [])
            
            if not box:
                bot.answer_callback_query(call.id, "⚠️ Storage is empty!", show_alert=True)
                return

            text = "📦 **STORAGE** (Select to Add)\n\n"
            markup = InlineKeyboardMarkup()
            
            for i, p in enumerate(box):
                markup.add(InlineKeyboardButton(f"📥 {p['name']} (Lv.{p['level']})", callback_data=f"party_do_add_{i}"))
            
            markup.add(InlineKeyboardButton("🔙 Back to Party", callback_data="party_back"))
            
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: CONFIRM ADD ---
        elif action.startswith("party_do_add_"):
            idx = int(action.split("_")[3])
            
            # Valid Index + Space Check
            if idx < len(user_data['box']):
                if len(user_data['party']) < 3:
                    added = user_data['box'].pop(idx)
                    user_data['party'].append(added)
                    
                    # SAVE
                    database.save_user(user_id, user_data)
                    
                    # Return to Main View
                    text, markup = render_party_ui(user_data)
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                    
                    bot.answer_callback_query(call.id, f"✅ {added['name']} joined the party!")
                else:
                    bot.answer_callback_query(call.id, "⚠️ Party is full (Max 3)!", show_alert=True)
            else:
                 # Stale data handling
                 text, markup = render_party_ui(user_data)
                 bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: BACK BUTTON ---
        elif action == "party_back":
            text, markup = render_party_ui(user_data)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

    except Exception as e:
        print(f"ERROR in party_manager: {e}")
        bot.answer_callback_query(call.id, "⚠️ An error occurred!", show_alert=True)
