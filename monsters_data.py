import random

def get_stats(hp_min, hp_max, atk_min, atk_max, def_min, def_max):
    """Rolls the base stats dynamically for the database."""
    return {
        "hp": random.randint(hp_min, hp_max),
        "atk": random.randint(atk_min, atk_max),
        "def": random.randint(def_min, def_max),
        "spd": random.randint(40, 80) # Defaulting speed since it wasn't in the JSON
    }

MONSTER_DB = [
    # ==========================
    # 🔥 FIRE MONSTERS
    # ==========================
    {
        "name": "Ignivar Prime", "rarity": "Legendary", "element": "Fire 🔥",
        "image": "AgACAgUAAxkBAAIPA2mf5qDo0jVckUqO0kEpx2UyDsi5AAINDmsbro0BVQRcDAaHY2V9AQADAgADeQADOgQ",
        "stats": get_stats(140, 180, 60, 95, 40, 70),
        "moves_data": [
            {"name": "Infernal Slash", "unlock_level": 1, "power": 75, "accuracy": 95, "element": "Fire"},
            {"name": "Blaze Dominion", "unlock_level": 20, "power": 100, "accuracy": 80, "element": "Fire", "effect": "Burn", "effect_chance": 0.25},
            {"name": "Cataclysm Flare", "unlock_level": 35, "power": 135, "accuracy": 65, "element": "Fire", "effect": "Burn", "effect_chance": 0.40}
        ]
    },
    {
        "name": "Inferno Rex", "rarity": "Epic", "element": "Fire 🔥",
        "image": "AgACAgUAAxkBAAIPm2mgDmRIsFlsdyKhX_LuXRJUUjdeAAJoD2sbro0BVSu5wrAJHxWeAQADAgADeQADOgQ",
        "stats": get_stats(120, 160, 45, 75, 30, 55),
        "moves_data": [
            {"name": "Flame Claw", "unlock_level": 1, "power": 65, "accuracy": 95, "element": "Fire"},
            {"name": "Lava Burst", "unlock_level": 15, "power": 90, "accuracy": 80, "element": "Fire", "effect": "Burn", "effect_chance": 0.20},
            {"name": "Hellfire Crash", "unlock_level": 30, "power": 115, "accuracy": 70, "element": "Fire", "effect": "Burn", "effect_chance": 0.30}
        ]
    },
    {
        "name": "Pyroclastor", "rarity": "Epic", "element": "Fire 🔥",
        "image": "AgACAgUAAxkBAAIQJGmgEvngm8rp-mNinFoIQXldYAjwAAJ9D2sbro0BVVPPFJAdsWUNAQADAgADeQADOgQ",
        "stats": get_stats(115, 150, 55, 85, 30, 50),
        "moves_data": [
            {"name": "Flare Strike", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Fire"},
            {"name": "Molten Impact", "unlock_level": 15, "power": 95, "accuracy": 80, "element": "Fire", "effect": "Burn", "effect_chance": 0.25},
            {"name": "Volcanic Rupture", "unlock_level": 30, "power": 120, "accuracy": 65, "element": "Fire", "effect": "Burn", "effect_chance": 0.35}
        ]
    },

    # ==========================
    # 💧 WATER (ICE) MONSTERS
    # ==========================
    {
        "name": "Glaciarch", "rarity": "Legendary", "element": "Water 💧",
        "image": "AgACAgUAAxkBAAIPGWmf-h14u-oUdSpGdunrXplfiKimAAIlD2sbro0BVfMyKrk2eb6fAQADAgADeQADOgQ",
        "stats": get_stats(160, 200, 50, 75, 55, 90),
        "moves_data": [
            {"name": "Frost Cleave", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Water"},
            {"name": "Glacial Prison", "unlock_level": 20, "power": 85, "accuracy": 80, "element": "Water", "effect": "Drench", "effect_chance": 0.20},
            {"name": "Absolute Zero", "unlock_level": 35, "power": 115, "accuracy": 70, "element": "Water", "effect": "Drench", "effect_chance": 0.30}
        ]
    },
    {
        "name": "Frostveil", "rarity": "Epic", "element": "Water 💧",
        "image": "AgACAgUAAxkBAAIQOGmgFWLcFF0znBoHL0MdjruEO5KvAAKHD2sbro0BVYxeVqsRi2phAQADAgADeQADOgQ",
        "stats": get_stats(150, 185, 40, 65, 55, 85),
        "moves_data": [
            {"name": "Ice Shield", "unlock_level": 1, "power": 60, "accuracy": 100, "element": "Water"},
            {"name": "Frozen Bulwark", "unlock_level": 15, "power": 75, "accuracy": 90, "element": "Water", "effect": "Drench", "effect_chance": 0.15},
            {"name": "Glacier Crash", "unlock_level": 30, "power": 105, "accuracy": 75, "element": "Water", "effect": "Drench", "effect_chance": 0.25}
        ]
    },

    # ==========================
    # ⚡ ELECTRIC (STORM) MONSTERS
    # ==========================
    {
        "name": "Zephyronis", "rarity": "Legendary", "element": "Electric ⚡",
        "image": "AgACAgUAAxkBAAIPRWmf-80rxByg2igYKSi2xK0bNYgQAAIoD2sbro0BVTYxJRaTWhpfAQADAgADeQADOgQ",
        "stats": get_stats(135, 175, 60, 95, 40, 70),
        "moves_data": [
            {"name": "Thunder Piercer", "unlock_level": 1, "power": 75, "accuracy": 95, "element": "Electric"},
            {"name": "Storm Break", "unlock_level": 20, "power": 95, "accuracy": 80, "element": "Electric", "effect": "Stun", "effect_chance": 0.30},
            {"name": "Skyfall Judgment", "unlock_level": 35, "power": 135, "accuracy": 65, "element": "Electric", "effect": "Stun", "effect_chance": 0.40}
        ]
    },
    {
        "name": "Tempestral", "rarity": "Epic", "element": "Electric ⚡",
        "image": "AgACAgUAAxkBAAIPwWmgDxwysNGw-HupXluibO38etFpAAJtD2sbro0BVWTOJAxBz5zSAQADAgADeQADOgQ",
        "stats": get_stats(115, 150, 50, 80, 35, 60),
        "moves_data": [
            {"name": "Volt Strike", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Electric"},
            {"name": "Thunder Rush", "unlock_level": 15, "power": 90, "accuracy": 80, "element": "Electric", "effect": "Stun", "effect_chance": 0.25},
            {"name": "Storm Rend", "unlock_level": 30, "power": 115, "accuracy": 70, "element": "Electric", "effect": "Stun", "effect_chance": 0.30}
        ]
    },
    {
        "name": "Voltaris", "rarity": "Epic", "element": "Electric ⚡",
        "image": "AgACAgUAAxkBAAIQTGmgFdiEhd37_agPhbv6wrDkFEbxAAKJD2sbro0BVY40YXqZYzGEAQADAgADeQADOgQ",
        "stats": get_stats(120, 155, 50, 80, 40, 65),
        "moves_data": [
            {"name": "Spark Claw", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Electric"},
            {"name": "Static Surge", "unlock_level": 15, "power": 85, "accuracy": 85, "element": "Electric", "effect": "Stun", "effect_chance": 0.30},
            {"name": "Thunder Collapse", "unlock_level": 30, "power": 110, "accuracy": 70, "element": "Electric", "effect": "Stun", "effect_chance": 0.35}
        ]
    },

    # ==========================
    # 🌿 GRASS (NATURE) MONSTERS
    # ==========================
    {
        "name": "Sylvanox", "rarity": "Legendary", "element": "Grass 🌿",
        "image": "AgACAgUAAxkBAAIPZWmgCutOe0KbOsBKjDFZEC1i1NIkAAJbD2sbro0BVTt3PrAFst2QAQADAgADeQADOgQ",
        "stats": get_stats(170, 210, 50, 80, 50, 85),
        "moves_data": [
            {"name": "Verdant Slash", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Grass"},
            {"name": "Nature Reclaim", "unlock_level": 20, "power": 80, "accuracy": 90, "element": "Grass", "effect": "Poison", "effect_chance": 0.50},
            {"name": "Thorn Cataclysm", "unlock_level": 35, "power": 120, "accuracy": 75, "element": "Grass"}
        ]
    },
    {
        "name": "Verdantor", "rarity": "Epic", "element": "Grass 🌿",
        "image": "AgACAgUAAxkBAAIP1WmgD3PiG_THoMm7b-oHfTtM4QABbQACcQ9rG66NAVUAAfn-yKSJ8iQBAAMCAAN5AAM6BA",
        "stats": get_stats(150, 185, 40, 65, 45, 75),
        "moves_data": [
            {"name": "Vine Slash", "unlock_level": 1, "power": 65, "accuracy": 95, "element": "Grass"},
            {"name": "Nature Pulse", "unlock_level": 15, "power": 80, "accuracy": 90, "element": "Grass", "effect": "Poison", "effect_chance": 0.40},
            {"name": "Thorn Burst", "unlock_level": 30, "power": 110, "accuracy": 75, "element": "Grass"}
        ]
    },
    {
        "name": "Briarthorn", "rarity": "Epic", "element": "Grass 🌿",
        "image": "AgACAgUAAxkBAAIQYGmgFj7M-SONdPTkPC9kQHZRlvxjAAKND2sbro0BVTgBR2cY_QeGAQADAgADeQADOgQ",
        "stats": get_stats(140, 175, 55, 80, 35, 60),
        "moves_data": [
            {"name": "Thorn Slash", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Grass"},
            {"name": "Wild Growth", "unlock_level": 15, "power": 85, "accuracy": 90, "element": "Grass", "effect": "Poison", "effect_chance": 0.40},
            {"name": "Bramble Rend", "unlock_level": 30, "power": 115, "accuracy": 70, "element": "Grass"}
        ]
    },

    # ==========================
    # 🌑 DARK (SHADOW) MONSTERS
    # ==========================
    {
        "name": "Noctyrr", "rarity": "Legendary", "element": "Dark 🌑",
        "image": "AgACAgUAAxkBAAIPLWmf-twwDV07sJ3bTVsySZnE-6fVAAImD2sbro0BVc9NjYLEZoH8AQADAgADeQADOgQ",
        "stats": get_stats(130, 170, 65, 100, 35, 65),
        "moves_data": [
            {"name": "Shadow Fang", "unlock_level": 1, "power": 75, "accuracy": 95, "element": "Dark"},
            {"name": "Abyss Drain", "unlock_level": 20, "power": 85, "accuracy": 85, "element": "Dark", "effect": "Blind", "effect_chance": 0.40},
            {"name": "Nightfall Execution", "unlock_level": 35, "power": 140, "accuracy": 60, "element": "Dark", "effect": "Fear", "effect_chance": 0.20}
        ]
    },
    {
        "name": "Umbryx", "rarity": "Epic", "element": "Dark 🌑",
        "image": "AgACAgUAAxkBAAIP62mgD9GxMRHLNrCEvMpO_hJ7vxr-AAJyD2sbro0BVd16FqhAN4CaAQADAgADeQADOgQ",
        "stats": get_stats(120, 160, 55, 85, 30, 55),
        "moves_data": [
            {"name": "Shadow Claw", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Dark"},
            {"name": "Dark Drain", "unlock_level": 15, "power": 85, "accuracy": 85, "element": "Dark", "effect": "Blind", "effect_chance": 0.30},
            {"name": "Abyss Crash", "unlock_level": 30, "power": 120, "accuracy": 65, "element": "Dark", "effect": "Fear", "effect_chance": 0.15}
        ]
    },
    {
        "name": "Nightfang", "rarity": "Epic", "element": "Dark 🌑",
        "image": "AgACAgUAAxkBAAIQdGmgFsHxsMwtNQcXkNvvoFUMQmbEAAKQD2sbro0BVSFuyZBAySmDAQADAgADeQADOgQ",
        "stats": get_stats(110, 145, 60, 90, 30, 50),
        "moves_data": [
            {"name": "Night Claw", "unlock_level": 1, "power": 75, "accuracy": 95, "element": "Dark"},
            {"name": "Shadow Rush", "unlock_level": 15, "power": 95, "accuracy": 80, "element": "Dark", "effect": "Blind", "effect_chance": 0.30},
            {"name": "Phantom Execution", "unlock_level": 30, "power": 125, "accuracy": 60, "element": "Dark", "effect": "Fear", "effect_chance": 0.15}
        ]
    },

    # ==========================
    # 🌟 LIGHT MONSTERS
    # ==========================
    {
        "name": "Solmyrion", "rarity": "Legendary", "element": "Light 🌟",
        "image": "AgACAgUAAxkBAAIPeWmgC671QiqMVzxTEIzcXdR2NoN4AAJiD2sbro0BVfXuzhKubC2lAQADAgADeQADOgQ",
        "stats": get_stats(150, 190, 55, 85, 55, 85),
        "moves_data": [
            {"name": "Radiant Edge", "unlock_level": 1, "power": 70, "accuracy": 100, "element": "Light"},
            {"name": "Solar Pulse", "unlock_level": 20, "power": 90, "accuracy": 85, "element": "Light", "effect": "Blessing", "effect_chance": 0.30},
            {"name": "Divine Verdict", "unlock_level": 35, "power": 125, "accuracy": 70, "element": "Light", "effect": "Shield", "effect_chance": 0.40}
        ]
    },
    {
        "name": "Luminaryx", "rarity": "Epic", "element": "Light 🌟",
        "image": "AgACAgUAAxkBAAIQiGmgFzCTJFlfvI_kwtg6rMNaZzKIAAKRD2sbro0BVVqZW67Ow3n6AQADAgADeQADOgQ",
        "stats": get_stats(130, 165, 50, 80, 45, 70),
        "moves_data": [
            {"name": "Light Pierce", "unlock_level": 1, "power": 75, "accuracy": 100, "element": "Light"},
            {"name": "Solar Lance", "unlock_level": 15, "power": 90, "accuracy": 90, "element": "Light", "effect": "Shield", "effect_chance": 0.20},
            {"name": "Celestial Strike", "unlock_level": 30, "power": 115, "accuracy": 75, "element": "Light", "effect": "Blessing", "effect_chance": 0.25}
        ]
    },
    {
        "name": "Radiantor", "rarity": "Epic", "element": "Light 🌟",
        "image": None, # Kept null since it was cut off
        "stats": get_stats(120, 160, 55, 85, 40, 65),
        "moves_data": [
            {"name": "Light Slash", "unlock_level": 1, "power": 70, "accuracy": 95, "element": "Light"},
            {"name": "Radiant Beam", "unlock_level": 15, "power": 85, "accuracy": 90, "element": "Light", "effect": "Shield", "effect_chance": 0.25},
            {"name": "Solar Eruption", "unlock_level": 30, "power": 120, "accuracy": 70, "element": "Light", "effect": "Blessing", "effect_chance": 0.30}
        ]
    },

    # ==========================
    # 🌍 EARTH MONSTERS (Added to prevent crashes!)
    # ==========================
    {
        "name": "Terrax", "rarity": "Epic", "element": "Earth 🌍",
        "image": None,
        "stats": get_stats(160, 200, 40, 70, 60, 100),
        "moves_data": [
            {"name": "Mud Slap", "unlock_level": 1, "power": 65, "accuracy": 95, "element": "Earth"},
            {"name": "Rock Smash", "unlock_level": 15, "power": 85, "accuracy": 90, "element": "Earth", "effect": "Root", "effect_chance": 0.30},
            {"name": "Earthquake", "unlock_level": 30, "power": 110, "accuracy": 80, "element": "Earth", "effect": "Root", "effect_chance": 0.40}
        ]
    }
]
