# monsters_data.py
import random

def generate_random_stats(base_min, base_max):
    return {
        "hp": random.randint(base_min + 20, base_max + 20),
        "atk": random.randint(base_min, base_max),
        "def": random.randint(base_min, base_max),
        "spd": random.randint(base_min, base_max)
    }

MONSTER_DB = [
    # ==========================
    # 🔥 FIRE MONSTERS
    # ==========================
    {
        "name": "Ignis Hound", "rarity": "Rare", "element": "Fire 🔥",
        "stats": generate_random_stats(40, 60),
        "moves_data": [
            {"name": "Ember", "power": 40, "element": "Fire", "accuracy": 100, "unlock_level": 1},
            {"name": "Flame Charge", "power": 65, "element": "Fire", "accuracy": 95, "unlock_level": 20},
            {"name": "Inferno", "power": 110, "element": "Fire", "accuracy": 80, "unlock_level": 40}
        ]
    },
    {
        "name": "Lava Golem", "rarity": "Epic", "element": "Fire 🔥",
        "stats": generate_random_stats(60, 80),
        "moves_data": [
            {"name": "Fire Punch", "power": 50, "element": "Fire", "accuracy": 100, "unlock_level": 1},
            {"name": "Magma Slam", "power": 80, "element": "Fire", "accuracy": 90, "unlock_level": 20},
            {"name": "Eruption", "power": 120, "element": "Fire", "accuracy": 70, "unlock_level": 40}
        ]
    },

    # ==========================
    # 💧 WATER MONSTERS
    # ==========================
    {
        "name": "Aqua Fox", "rarity": "Rare", "element": "Water 💧",
        "stats": generate_random_stats(40, 60),
        "moves_data": [
            {"name": "Water Gun", "power": 40, "element": "Water", "accuracy": 100, "unlock_level": 1},
            {"name": "Bubble Beam", "power": 65, "element": "Water", "accuracy": 95, "unlock_level": 20},
            {"name": "Hydro Pump", "power": 110, "element": "Water", "accuracy": 80, "unlock_level": 40}
        ]
    },
    {
        "name": "Tidal Serpent", "rarity": "Epic", "element": "Water 💧",
        "stats": generate_random_stats(60, 80),
        "moves_data": [
            {"name": "Splash Strike", "power": 45, "element": "Water", "accuracy": 100, "unlock_level": 1},
            {"name": "Aqua Tail", "power": 75, "element": "Water", "accuracy": 90, "unlock_level": 20},
            {"name": "Tsunami", "power": 115, "element": "Water", "accuracy": 85, "unlock_level": 40}
        ]
    },

    # ==========================
    # ⚡ ELECTRIC MONSTERS
    # ==========================
    {
        "name": "Volt Mouse", "rarity": "Rare", "element": "Electric ⚡",
        "stats": generate_random_stats(35, 65),
        "moves_data": [
            {"name": "Thunder Shock", "power": 40, "element": "Electric", "accuracy": 100, "unlock_level": 1},
            {"name": "Spark", "power": 65, "element": "Electric", "accuracy": 95, "unlock_level": 20},
            {"name": "Thunderbolt", "power": 95, "element": "Electric", "accuracy": 90, "unlock_level": 40}
        ]
    },
    {
        "name": "Storm Griffin", "rarity": "Legendary", "element": "Electric ⚡",
        "stats": generate_random_stats(80, 100),
        "moves_data": [
            {"name": "Zap", "power": 50, "element": "Electric", "accuracy": 100, "unlock_level": 1},
            {"name": "Lightning Strike", "power": 85, "element": "Electric", "accuracy": 90, "unlock_level": 20},
            {"name": "Thunderstorm", "power": 130, "element": "Electric", "accuracy": 75, "unlock_level": 40}
        ]
    },

    # ==========================
    # 🌍 EARTH MONSTERS
    # ==========================
    {
        "name": "Rock Rhino", "rarity": "Rare", "element": "Earth 🌍",
        "stats": generate_random_stats(50, 70),
        "moves_data": [
            {"name": "Earth Bump", "power": 40, "element": "Earth", "accuracy": 100, "unlock_level": 1},
            {"name": "Rock Throw", "power": 60, "element": "Earth", "accuracy": 90, "unlock_level": 20},
            {"name": "Earthquake", "power": 100, "element": "Earth", "accuracy": 85, "unlock_level": 40}
        ]
    },
    {
        "name": "Crystal Tortoise", "rarity": "Epic", "element": "Earth 🌍",
        "stats": generate_random_stats(70, 90),
        "moves_data": [
            {"name": "Mud Slap", "power": 45, "element": "Earth", "accuracy": 100, "unlock_level": 1},
            {"name": "Boulder Crash", "power": 75, "element": "Earth", "accuracy": 85, "unlock_level": 20},
            {"name": "Gaia Tremor", "power": 115, "element": "Earth", "accuracy": 80, "unlock_level": 40}
        ]
    },

    # ==========================
    # 🌿 GRASS MONSTERS
    # ==========================
    {
        "name": "Leaf Sprite", "rarity": "Rare", "element": "Grass 🌿",
        "stats": generate_random_stats(40, 60),
        "moves_data": [
            {"name": "Vine Whip", "power": 45, "element": "Grass", "accuracy": 100, "unlock_level": 1},
            {"name": "Razor Leaf", "power": 65, "element": "Grass", "accuracy": 95, "unlock_level": 20},
            {"name": "Solar Beam", "power": 120, "element": "Grass", "accuracy": 70, "unlock_level": 40}
        ]
    },
    {
        "name": "Thorn Treant", "rarity": "Epic", "element": "Grass 🌿",
        "stats": generate_random_stats(65, 85),
        "moves_data": [
            {"name": "Branch Poke", "power": 50, "element": "Grass", "accuracy": 100, "unlock_level": 1},
            {"name": "Wood Hammer", "power": 85, "element": "Grass", "accuracy": 90, "unlock_level": 20},
            {"name": "Forest Wrath", "power": 110, "element": "Grass", "accuracy": 85, "unlock_level": 40}
        ]
    },

    # ==========================
    # 🌑 DARK MONSTERS
    # ==========================
    {
        "name": "Shadow Cat", "rarity": "Rare", "element": "Dark 🌑",
        "stats": generate_random_stats(45, 65),
        "moves_data": [
            {"name": "Scratch", "power": 40, "element": "Dark", "accuracy": 100, "unlock_level": 1},
            {"name": "Night Slash", "power": 70, "element": "Dark", "accuracy": 95, "unlock_level": 20},
            {"name": "Dark Pulse", "power": 95, "element": "Dark", "accuracy": 90, "unlock_level": 40}
        ]
    },
    {
        "name": "Void Dragon", "rarity": "Mythic", "element": "Dark 🌑",
        "stats": generate_random_stats(90, 110),
        "moves_data": [
            {"name": "Bite", "power": 60, "element": "Dark", "accuracy": 100, "unlock_level": 1},
            {"name": "Shadow Claw", "power": 90, "element": "Dark", "accuracy": 95, "unlock_level": 20},
            {"name": "Oblivion Wing", "power": 140, "element": "Dark", "accuracy": 80, "unlock_level": 40}
        ]
    },

    # ==========================
    # 🌟 LIGHT MONSTERS
    # ==========================
    {
        "name": "Sunbird", "rarity": "Rare", "element": "Light 🌟",
        "stats": generate_random_stats(40, 65),
        "moves_data": [
            {"name": "Flash", "power": 40, "element": "Light", "accuracy": 100, "unlock_level": 1},
            {"name": "Luminous Strike", "power": 65, "element": "Light", "accuracy": 95, "unlock_level": 20},
            {"name": "Solar Flare", "power": 100, "element": "Light", "accuracy": 85, "unlock_level": 40}
        ]
    },
    {
        "name": "Celestial Knight", "rarity": "Sacred", "element": "Light 🌟",
        "stats": generate_random_stats(100, 120),
        "moves_data": [
            {"name": "Holy Smite", "power": 60, "element": "Light", "accuracy": 100, "unlock_level": 1},
            {"name": "Radiant Blade", "power": 95, "element": "Light", "accuracy": 90, "unlock_level": 20},
            {"name": "Divine Judgment", "power": 150, "element": "Light", "accuracy": 75, "unlock_level": 40}
        ]
    }
]
