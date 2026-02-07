# database.py
import config

# In-Memory Database (Reset when bot stops)
# For permanent storage, use SQLite or JSON file saving
USERS_DB = {}
BATTLES_DB = {}

def get_user(user_id):
    """Retrieve user data or initialize new user."""
    if user_id not in USERS_DB:
        USERS_DB[user_id] = {
            "gold": 1000,
            "inventory": {"basic_orb": 5},
            "team": []
        }
    return USERS_DB[user_id]

def get_battle(user_id):
    """Get the active battle for a user."""
    return BATTLES_DB.get(user_id)

def create_battle(user_id, battle_data):
    """Start a new battle."""
    BATTLES_DB[user_id] = battle_data

def end_battle(user_id):
    """End the current battle."""
    if user_id in BATTLES_DB:
        del BATTLES_DB[user_id]
