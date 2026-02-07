import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import database

# ==========================================
# 1. HELPER: UI GENERATOR (Crash-Proof)
# ==========================================
def render_party_ui(user_data):
    """
    Creates the text and buttons for the party dashboard.
    Uses .get() to prevent crashes if data is missing.
    """
    party = user_data.get('party', [])
    
    text = "👥 **ACTIVE PARTY**\n\n"
    markup = InlineKeyboardMarkup()
    
    if not party:
        text += "_(Your party is empty)_"
    else:
        for i, p in enumerate(party):
            # SAFELY get values. If 'name' is missing, calls it 'Unknown'.
            name = p.get('name', 'Unknown')
            lvl = p.get('level', 1)
            curr = int(p.get('curr_hp', 0))
            max_hp = int(p.get('max_hp', 100))
            
            text += f"{i+1}. {name} (Lv.{lvl}) - {curr}/{max_hp} HP\n"
            markup.add(InlineKeyboardButton(f"❌ Remove: {name}", callback_data=f"party_remove_{i}"))
    
    # Show "Add" button only if space exists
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
        
        # We remove parse_mode="Markdown" temporarily to prevent format errors
        bot.send_message(message.chat.id, text, reply_markup=markup)
        
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ Error loading party: {str(e)}")


def show_beasts(message, bot):
    try:
        user_id = message.from_user.id
        user_data = database.get_user(user_id)
        box = user_data.get('box', [])

        if not box:
            bot.reply_to(message, "📦 **Storage is empty.**\nUse /hunt to catch monsters!", parse_mode="Markdown")
            return

        text = f"📦 **BEAST STORAGE ({len(box)})**\n\n"
        for i, p in enumerate(box):
            text += f"▪️ {i+1}. **{p.get('name', 'Unknown')}** - Lv.{p.get('level', 1)}\n"

        bot.send_message(message.chat.id, text, parse_mode="Markdown")
        
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ Error loading box: {str(e)}")


# ==========================================
# 3. CALLBACK HANDLER
# ==========================================

def handle_callback(call, bot):
    # Always stop the spinner first
    bot.answer_callback_query(call.id)
    
    try:
        user_id = call.from_user.id
        user_data = database.get_user(user_id)
        action = call.data
        
        # --- LOGIC: REMOVE MEMBER ---
        if action.startswith("party_remove_"):
            idx = int(action.split("_")[2])
            
            # 1. Check if index is valid
            if idx < len(user_data['party']):
                removed = user_data['party'].pop(idx)
                
                # Heal and Move
                removed['curr_hp'] = removed.get('max_hp', 100) 
                user_data['box'].append(removed)
                
                # Save & Update
                database.save_user(user_id, user_data)
                
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                bot.answer_callback_query(call.id, f"✅ {removed['name']} moved to Storage!")
            else:
                # 2. If index is invalid (stale button), REFRESH anyway
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                bot.answer_callback_query(call.id, "⚠️ List was outdated. Refreshed!", show_alert=True)

        # --- LOGIC: SHOW STORAGE MENU ---
        elif action == "party_add_menu":
            box = user_data.get('box', [])
            
            if not box:
                bot.answer_callback_query(call.id, "⚠️ Storage is empty!", show_alert=True)
                return

            text = "📦 **STORAGE** (Select to Add)\n\n"
            markup = InlineKeyboardMarkup()
            
            for i, p in enumerate(box):
                name = p.get('name', 'Unknown')
                lvl = p.get('level', 1)
                markup.add(InlineKeyboardButton(f"📥 {name} (Lv.{lvl})", callback_data=f"party_do_add_{i}"))
            
            markup.add(InlineKeyboardButton("🔙 Back to Party", callback_data="party_back"))
            
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

        # --- LOGIC: CONFIRM ADD ---
        elif action.startswith("party_do_add_"):
            idx = int(action.split("_")[3])
            
            # 1. Check if index is valid
            if idx < len(user_data['box']):
                if len(user_data['party']) < 3:
                    added = user_data['box'].pop(idx)
                    user_data['party'].append(added)
                    
                    database.save_user(user_id, user_data)
                    
                    text, markup = render_party_ui(user_data)
                    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                    bot.answer_callback_query(call.id, f"✅ {added['name']} joined!")
                else:
                    bot.answer_callback_query(call.id, "⚠️ Party is full!", show_alert=True)
            else:
                # 2. If index is invalid, REFRESH
                text, markup = render_party_ui(user_data)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)
                bot.answer_callback_query(call.id, "⚠️ Item not found. Refreshed!", show_alert=True)

        # --- LOGIC: BACK BUTTON ---
        elif action == "party_back":
            text, markup = render_party_ui(user_data)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=markup)

    except Exception as e:
        print(f"Error in party_manager: {e}")
        # Send error to chat so you know what happened
        bot.send_message(call.message.chat.id, f"⚠️ An error occurred: {str(e)}")
