import config

# In-Memory Database (Resets on restart unless you add JSON/SQL saving later)
USERS_DB = {}
BATTLES_DB = {}
SUDO_SET = set(config.SUDO_USERS)

# ===========================
# 👤 USER MANAGEMENT
# ===========================

def get_user(user_id):
    """
    Retrieves a user's data. If they don't exist, creates a new profile.
    Also handles 'migration' by adding new fields to old users if missing.
    """
    if user_id not in USERS_DB:
        # Create New User Profile
        USERS_DB[user_id] = {
            "gold": 1000,
            "diamond": 5,          # Premium Currency
            "player_level": 1,     # Profile Level
            "player_xp": 0,        # Experience Points
            "inventory": {
                "basic_orb": 5, 
                "xp_potion_s": 2   # Starter Potions
            },
            "party": [],           # Active Team (Max 3)
            "box": []              # Storage
        }
    
    # --- MIGRATION CHECK ---
    # Ensures existing users get new fields without resetting
    user = USERS_DB[user_id]
    
    if "diamond" not in user:
        user["diamond"] = 5
    if "player_level" not in user:
        user["player_level"] = 1
    if "player_xp" not in user:
        user["player_xp"] = 0
    if "inventory" not in user:
        user["inventory"] = {}
        
    return user

# ===========================
# ⚔️ BATTLE MANAGEMENT
# ===========================

def get_battle(user_id):
    return BATTLES_DB.get(user_id)

def create_battle(user_id, battle_data):
    # Store battle for P1
    BATTLES_DB[user_id] = battle_data
    
    # If PvP, store for P2 as well so both can interact
    if battle_data.get('mode') == 'pvp':
        BATTLES_DB[battle_data['p2_id']] = battle_data

def end_battle(user_id):
    battle = BATTLES_DB.get(user_id)
    if battle:
        if battle.get('mode') == 'pvp':
            p1 = battle['p1_id']
            p2 = battle['p2_id']
            if p1 in BATTLES_DB: del BATTLES_DB[p1]
            if p2 in BATTLES_DB: del BATTLES_DB[p2]
        else:
            if user_id in BATTLES_DB: del BATTLES_DB[user_id]

# ===========================
# 🛡️ ADMIN MANAGEMENT
# ===========================

def is_sudo(user_id):
    return user_id in SUDO_SET

def add_sudo(user_id):
    SUDO_SET.add(user_id)

def max_all_users():
    """
    BETA FEATURE: Maxes out resources for everyone.
    """
    for uid in USERS_DB:
        user = USERS_DB[uid]
        user['gold'] = 999999999
        user['diamond'] = 999999
        
        # Max out all items defined in config
        for item_key in config.ITEMS:
            user['inventory'][item_key] = 999
            
        # Heal Party
        for p in user['party']:
            p['curr_hp'] = p['max_hp']
            
