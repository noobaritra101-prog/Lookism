# database.py
import config

USERS_DB = {}
BATTLES_DB = {}

def get_user(user_id):
    if user_id not in USERS_DB:
        USERS_DB[user_id] = {
            "gold": 1000,
            "inventory": {"basic_orb": 5},
            "party": [],  # Max 3 monsters here
            "box": []     # Unlimited monsters here
        }
        
        # MIGRATION: If old user has 'team', move it to 'party'
        if "team" in USERS_DB[user_id]:
            old_team = USERS_DB[user_id].pop("team")
            USERS_DB[user_id]["party"] = old_team[:3]
            USERS_DB[user_id]["box"] = old_team[3:]
            
    return USERS_DB[user_id]

def get_battle(user_id):
    return BATTLES_DB.get(user_id)

def create_battle(user_id, battle_data):
    BATTLES_DB[user_id] = battle_data

def end_battle(user_id):
    if user_id in BATTLES_DB:
        del BATTLES_DB[user_id]
        
