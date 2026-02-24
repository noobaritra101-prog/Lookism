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
ITEMS = {
    # --- ORBS ---
    "basic_orb":     {"name": "💫 Basic Orb",     "type": "orb",    "power": 1.0,   "price": 200,   "currency": "gold"},
    "quick_orb":     {"name": "⚡ Quick Orb",     "type": "orb",    "power": 1.5,   "price": 500,   "currency": "gold"},
    "ultra_orb":     {"name": "🔵 Ultra Orb",     "type": "orb",    "power": 2.0,   "price": 1200,  "currency": "gold"},
    "legendary_orb": {"name": "🟡 Legendary Orb", "type": "orb",    "power": 4.0,   "price": 5000,  "currency": "gold"},
    "mystic_orb":    {"name": "🟣 Mystic Orb",    "type": "orb",    "power": 6.0,   "price": 50,    "currency": "diamond"}, 
    "sacred_orb":    {"name": "🌟 Sacred Orb",    "type": "orb",    "power": 999.0, "price": 250,   "currency": "diamond"}, 

    # --- POTIONS ---
    "xp_potion_s":   {"name": "🧪 XP Potion (S)", "type": "potion", "xp": 100,    "price": 1000,  "currency": "gold"},
    "xp_potion_m":   {"name": "🧪 XP Potion (M)", "type": "potion", "xp": 500,    "price": 5000,  "currency": "gold"},
    "xp_potion_l":   {"name": "🧪 XP Potion (L)", "type": "potion", "xp": 1000,   "price": 10,    "currency": "diamond"}, 
}

# Helper Dictionaries 
ORBS = {k: v for k, v in ITEMS.items() if v['type'] == 'orb'}
POTIONS = {k: v for k, v in ITEMS.items() if v['type'] == 'potion'}

# ==========================================
# 👤 PLAYER PROGRESSION
# ==========================================

PLAYER_XP_MULTIPLIER = 100 

RANKS = {
    1: "Novice Tamer",
    5: "Rookie Ranger",
    10: "Skilled Hunter",
    20: "Elite Tamer",
    30: "Beast Master",
    50: "Legendary Hero",
    100: "Mythical Deity"
}

LEVEL_UP_REWARDS = {
    "gold": 500,    
    "diamond": 1    
}

# ==========================================
# 🐉 GAME CONSTANTS & ENCOUNTERS
# ==========================================

DUNGEON_APPEAR_CHANCE = 0.05

RARITY_CONFIG = {
    "Common":    {"rate": 0.60,  "mult": 1.0, "catch_rate": 40,  "color": "🟢"},
    "Rare":      {"rate": 0.30,  "mult": 1.2, "catch_rate": 25,  "color": "🟣"},
    "Epic":      {"rate": 0.09,  "mult": 1.4, "catch_rate": 10,  "color": "🟠"},
    "Legendary": {"rate": 0.01,  "mult": 1.8, "catch_rate": 3,   "color": "🔴"},
    "Mythic":    {"rate": 0.005, "mult": 2.5, "catch_rate": 1,   "color": "🟡"},
    "Sacred":    {"rate": 0.001, "mult": 4.0, "catch_rate": 0.1, "color": "💫"}
}

# 🔴 STRICT ELEMENT LIST
ELEMENTS = [
    "Fire 🔥", 
    "Water 💧", 
    "Electric ⚡", 
    "Earth 🌍", 
    "Grass 🌿", 
    "Dark 🌑", 
    "Light 🌟"
]

# Starter Monsters
STARTERS = {
    "fire_slime":  {"name": "Fire Slime",  "element": "Fire 🔥",  "moves": ["Ember", "Scratch", "Growl"]},
    "water_slime": {"name": "Water Slime", "element": "Water 💧", "moves": ["Bubble", "Tackle", "Splash"]},
    "grass_slime": {"name": "Grass Slime", "element": "Grass 🌿", "moves": ["Vine Whip", "Tackle", "Absorb"]},
}

# ==========================================
# 🏰 DUNGEON CONFIGURATION
# ==========================================
DUNGEONS = {
    "normal": {
        "name": "Mystic Forest",
        "level": 5,              
        "encounters": 12,        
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

# ==========================================
# ⚔️ COMBAT MECHANICS
# ==========================================

TYPE_CHART = {
    "Fire": {"Grass": 1.5, "Water": 0.75, "Earth": 0.75},
    "Water": {"Fire": 1.5, "Earth": 1.5, "Electric": 0.75, "Grass": 0.75},
    "Electric": {"Water": 1.5, "Earth": 0.75},
    "Earth": {"Electric": 1.5, "Fire": 1.5, "Water": 0.75, "Grass": 0.75},
    "Grass": {"Water": 1.5, "Earth": 1.5, "Fire": 0.75},
    "Dark": {"Light": 2.0},
    "Light": {"Dark": 2.0}
}

STATUS_EFFECTS = {
    "Burn": {
        "element": "Fire", "duration": 3, 
        "effect": "Deals 5% max HP per turn and reduces Attack by 20%",
        "dot": 0.05, "attack_multiplier": 0.8
    },
    "Drench": {
        "element": "Water", "duration": 2, 
        "effect": "Reduces Speed by 25% and increases Electric damage taken by 25%",
        "speed_multiplier": 0.75, "electric_damage_taken": 1.25
    },
    "Stun": {
        "element": "Electric", "duration": 2, 
        "effect": "30% chance to skip turn and reduces Speed by 20%",
        "skip_chance": 0.30, "speed_multiplier": 0.8
    },
    "Root": {
        "element": "Earth", "duration": 3, 
        "effect": "Prevents switching and reduces Speed by 30%",
        "speed_multiplier": 0.7, "cannot_switch": True
    },
    "Poison": {
        "element": "Grass", "duration": 4, 
        "effect": "Deals 8% max HP per turn",
        "dot": 0.08
    },
    "Blind": {
        "element": "Dark", "duration": 3, 
        "effect": "20% chance for attacks to miss",
        "miss_chance": 0.20
    },
    "Fear": {
        "element": "Dark", "duration": 2, 
        "effect": "15% chance to skip turn and reduces Attack by 15%",
        "skip_chance": 0.15, "attack_multiplier": 0.85
    },
    "Shield": {
        "element": "Light", "duration": 2, 
        "effect": "Reduces incoming damage by 25%",
        "damage_taken_multiplier": 0.75
    },
    "Blessing": {
        "element": "Light", "duration": 2, 
        "effect": "Heals 10% max HP per turn and removes one negative status",
        "heal": 0.10, "cleanse": True
    }
}
