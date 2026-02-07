# config.py

# ⚠️ REPLACE THESE
BOT_TOKEN = "7613635121:AAFeMhGZzZBQYes41OQctO3QgFTquu6oLas" 
OWNER_ID = 5716292610 

# Initial Sudo List (Owner is always sudo)
# Added 7708811819 to the list
SUDO_USERS = [OWNER_ID, 7708811819]

# --- GAME CONSTANTS ---
RARITY_CONFIG = {
    "Common": {"rate": 0.60, "mult": 1.0, "catch_rate": 40, "color": "🟢"},
    "Rare": {"rate": 0.30, "mult": 1.2, "catch_rate": 25, "color": "🟣"},
    "Epic": {"rate": 0.09, "mult": 1.4, "catch_rate": 10, "color": "🟠"},
    "Legendary": {"rate": 0.01, "mult": 1.8, "catch_rate": 3, "color": "🔴"},
    "Mythic": {"rate": 0.005, "mult": 2.5, "catch_rate": 1, "color": "🟡"},
    "Sacred": {"rate": 0.001, "mult": 3.5, "catch_rate": 0.1, "color": "💫"}
}

ELEMENTS = ["Fire 🔥", "Water 💧", "Earth 🌿", "Wind 🌪", "Thunder ⚡", "Ice ❄️", "Light ✨", "Dark 🌑"]

ORBS = {
    "basic_orb": {"name": "💫 Basic Orb", "power": 1.0, "price": 200},
    "quick_orb": {"name": "⚡ Quick Orb", "power": 1.5, "price": 500},
    "ultra_orb": {"name": "🔵 Ultra Orb", "power": 2.0, "price": 1200},
    "legendary_orb": {"name": "🟡 Legendary Orb", "power": 4.0, "price": 5000},
    "mystic_orb": {"name": "🟣 Mystic Orb", "power": 6.0, "price": 10000},
    "sacred_orb": {"name": "🌟 Sacred Orb", "power": 999.0, "price": 50000}
}

STARTERS = {
    "fire_slime": {"name": "Fire Slime", "element": "Fire 🔥", "moves": ["Ember", "Scratch", "Growl"]},
    "water_slime": {"name": "Water Slime", "element": "Water 💧", "moves": ["Bubble", "Tackle", "Splash"]},
    "grass_slime": {"name": "Grass Slime", "element": "Earth 🌿", "moves": ["Vine Whip", "Tackle", "Absorb"]},
}
