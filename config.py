# config.py

# ==========================================
# 🔑 BOT CREDENTIALS
# ==========================================
# ⚠️ REPLACE THESE WITH YOUR ACTUAL DETAILS
BOT_TOKEN = "7613635121:AAFeMhGZzZBQYes41OQctO3QgFTquu6oLas" 
OWNER_ID = 5716292610 

# Admin List (Owner + Sudo Users)
SUDO_USERS = [OWNER_ID, 7708811819]

# ==========================================
# 💰 ECONOMY & ITEMS
# ==========================================

# Master Item Database
# Types: 'orb' (Catching), 'potion' (Consumable)
# Currency: 'gold' 🟡, 'diamond' 💎
ITEMS = {
    # --- ORBS ---
    "basic_orb":     {"name": "💫 Basic Orb",     "type": "orb",    "power": 1.0,   "price": 200,   "currency": "gold"},
    "quick_orb":     {"name": "⚡ Quick Orb",     "type": "orb",    "power": 1.5,   "price": 500,   "currency": "gold"},
    "ultra_orb":     {"name": "🔵 Ultra Orb",     "type": "orb",    "power": 2.0,   "price": 1200,  "currency": "gold"},
    "legendary_orb": {"name": "🟡 Legendary Orb", "type": "orb",    "power": 4.0,   "price": 5000,  "currency": "gold"},
    "mystic_orb":    {"name": "🟣 Mystic Orb",    "type": "orb",    "power": 6.0,   "price": 50,    "currency": "diamond"}, # Premium
    "sacred_orb":    {"name": "🌟 Sacred Orb",    "type": "orb",    "power": 999.0, "price": 250,   "currency": "diamond"}, # Premium

    # --- POTIONS ---
    "xp_potion_s":   {"name": "🧪 XP Potion (S)", "type": "potion", "xp": 100,    "price": 1000,  "currency": "gold"},
    "xp_potion_m":   {"name": "🧪 XP Potion (M)", "type": "potion", "xp": 500,    "price": 5000,  "currency": "gold"},
    "xp_potion_l":   {"name": "🧪 XP Potion (L)", "type": "potion", "xp": 1000,   "price": 10,    "currency": "diamond"}, # Premium
}

# Helper Dictionaries (Derived from ITEMS for cleaner logic in other files)
ORBS = {k: v for k, v in ITEMS.items() if v['type'] == 'orb'}
POTIONS = {k: v for k, v in ITEMS.items() if v['type'] == 'potion'}

# ==========================================
# 👤 PLAYER PROGRESSION
# ==========================================

# XP required to reach next level = Current Level * 100
PLAYER_XP_MULTIPLIER = 100 

# Ranks based on Player Level
RANKS = {
    1: "Novice Tamer",
    5: "Rookie Ranger",
    10: "Skilled Hunter",
    20: "Elite Tamer",
    30: "Beast Master",
    50: "Legendary Hero",
    100: "Mythical Deity"
}

# Rewards given when a player levels up
LEVEL_UP_REWARDS = {
    "gold": 500,     # Gold per level
    "diamond": 1     # Diamonds per level
}

# ==========================================
# 🐉 GAME CONSTANTS
# ==========================================

# Dungeon Trigger Chance (5%)
DUNGEON_APPEAR_CHANCE = 0.05

# Rarity Systems
RARITY_CONFIG = {
    "Common":    {"rate": 0.60,  "mult": 1.0, "catch_rate": 40,  "color": "🟢"},
    "Rare":      {"rate": 0.30,  "mult": 1.2, "catch_rate": 25,  "color": "🟣"},
    "Epic":      {"rate": 0.09,  "mult": 1.4, "catch_rate": 10,  "color": "🟠"},
    "Legendary": {"rate": 0.01,  "mult": 1.8, "catch_rate": 3,   "color": "🔴"},
    "Mythic":    {"rate": 0.005, "mult": 2.5, "catch_rate": 1,   "color": "🟡"},
    "Sacred":    {"rate": 0.001, "mult": 4.0, "catch_rate": 0.1, "color": "💫"}
}

ELEMENTS = ["Fire 🔥", "Water 💧", "Earth 🌿", "Wind 🌪", "Thunder ⚡", "Ice ❄️", "Light ✨", "Dark 🌑"]

# Starter Monsters
STARTERS = {
    "fire_slime":  {"name": "Fire Slime",  "element": "Fire 🔥",  "moves": ["Ember", "Scratch", "Growl"]},
    "water_slime": {"name": "Water Slime", "element": "Water 💧", "moves": ["Bubble", "Tackle", "Splash"]},
    "grass_slime": {"name": "Grass Slime", "element": "Earth 🌿", "moves": ["Vine Whip", "Tackle", "Absorb"]},
}

# ==========================================
# 🏰 DUNGEON CONFIGURATION
# ==========================================
DUNGEONS = {
    "normal": {
        "name": "Mystic Forest",
        "level": 5,              # Level Boost for monsters
        "encounters": 12,        # Total fights before completion
        "allowed_rarities": ["Common", "Rare", "Epic", "Legendary"],
        "boss_rarity": "Legendary"
    },
    "legendary": {
        "name": "Dragon's Lair",
        "level": 25,
        "encounters": 12,
        "allowed_rarities": ["Rare", "Epic", "Legendary", "Mythic"],
        "boss_rarity": "Mythic"
    },
    "sacred": {
        "name": "Sacred Ruins",
        "level": 50,
        "encounters": 12,
        "allowed_rarities": ["Epic", "Legendary", "Mythic", "Sacred"],
        "boss_rarity": "Sacred"
    }
}
