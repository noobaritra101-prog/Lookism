import config

USERS_DB = {}
BATTLES_DB = {}
SUDO_SET = set(config.SUDO_USERS)

def get_user(user_id):
    if user_id not in USERS_DB:
        USERS_DB[user_id] = {
            "name": "Player", # Added name default just in case
            "gold": 1000,
            "inventory": {"basic_orb": 5},
            "party": [],
            "box": []
        }
    return USERS_DB[user_id]

# ✅ ADDED THIS FUNCTION TO FIX THE CRASH
def save_user(user_id, data):
    # Since this is RAM-only for testing, we just update the dictionary
    USERS_DB[user_id] = data

# --- BATTLE MANAGERS ---
def get_battle(user_id):
    return BATTLES_DB.get(user_id)

def create_battle(user_id, battle_data):
    # For PvP, map BOTH users to the same battle object
    BATTLES_DB[user_id] = battle_data
    if battle_data['mode'] == 'pvp':
        BATTLES_DB[battle_data['p2_id']] = battle_data

def end_battle(user_id):
    battle = BATTLES_DB.get(user_id)
    if battle:
        # Clean up both keys for PvP
        if battle['mode'] == 'pvp':
            p1 = battle['p1_id']
            p2 = battle['p2_id']
            if p1 in BATTLES_DB: del BATTLES_DB[p1]
            if p2 in BATTLES_DB: del BATTLES_DB[p2]
        else:
            if user_id in BATTLES_DB: del BATTLES_DB[user_id]

# --- ADMIN FUNCTIONS ---
def is_sudo(user_id):
    return user_id in SUDO_SET

def add_sudo(user_id):
    SUDO_SET.add(user_id)

def max_all_users():
    """Gives infinite resources to everyone in the DB."""
    for uid in USERS_DB:
        USERS_DB[uid]['gold'] = 999999999
        # Ensure inventory exists before adding orbs
        if 'inventory' not in USERS_DB[uid]:
            USERS_DB[uid]['inventory'] = {}
            
        for k in config.ORBS:
            USERS_DB[uid]['inventory'][k] = 999
