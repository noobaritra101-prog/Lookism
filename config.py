# config.py

# ⚠️ REPLACE THESE WITH YOUR ACTUAL DETAILS
BOT_TOKEN = "7613635121:AAFeMhGZzZBQYes41OQctO3QgFTquu6oLas" 
OWNER_ID = 5716292610 

# Admin List (Owner + Sudo Users)
SUDO_USERS = [OWNER_ID, 7708811819]

# --- GAME CONSTANTS ---
DUNGEON_APPEAR_CHANCE = 40  # 5% chance to trigger a Dungeon on /hunt

# Rarity Systems: Rate (Probability), Mult (Stat Multiplier), Catch Rate (Base %), Color
RARITY_CONFIG = {
    "Common":    {"rate": 0.60,  "mult": 1.0, "catch_rate": 40,  "color": "🟢"},
    "Rare":      {"rate": 0.30,  "mult": 1.2, "catch_rate": 25,  "color": "🟣"},
    "Epic":      {"rate": 0.09,  "mult": 1.4, "catch_rate": 10,  "color": "🟠"},
    "Legendary": {"rate": 0.01,  "mult": 1.8, "catch_rate": 3,   "color": "🔴"},
    "Mythic":    {"rate": 0.005, "mult": 2.5, "catch_rate": 1,   "color": "🟡"},
    "Sacred":    {"rate": 0.001, "mult": 4.0, "catch_rate": 0.1, "color": "💫"}
}

ELEMENTS = ["Fire 🔥", "Water 💧", "Earth 🌿", "Wind 🌪", "Thunder ⚡", "Ice ❄️", "Light ✨", "Dark 🌑"]

# Shop Items
ORBS = {
    "basic_orb":     {"name": "💫 Basic Orb",     "power": 1.0,   "price": 200},
    "quick_orb":     {"name": "⚡ Quick Orb",     "power": 1.5,   "price": 500},
    "ultra_orb":     {"name": "🔵 Ultra Orb",     "power": 2.0,   "price": 1200},
    "legendary_orb": {"name": "🟡 Legendary Orb", "power": 4.0,   "price": 5000},
    "mystic_orb":    {"name": "🟣 Mystic Orb",    "power": 6.0,   "price": 10000},
    "sacred_orb":    {"name": "🌟 Sacred Orb",    "power": 999.0, "price": 50000}
}

# Starter Monsters
STARTERS = {
    "fire_slime":  {"name": "Fire Slime",  "element": "Fire 🔥",  "moves": ["Ember", "Scratch", "Growl"]},
    "water_slime": {"name": "Water Slime", "element": "Water 💧", "moves": ["Bubble", "Tackle", "Splash"]},
    "grass_slime": {"name": "Grass Slime", "element": "Earth 🌿", "moves": ["Vine Whip", "Tackle", "Absorb"]},
}

# --- DUNGEON CONFIGURATION ---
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
