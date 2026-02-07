# monsters_data.py

# This is your temporary database.
# Format: "internal_id": {name, element, rarity, moves}

MONSTER_DB = [
    # --- COMMON (60%) ---
    {
        "name": "Rock Golem",
        "element": "Earth 🌿",
        "rarity": "Common",
        "moves": ["Rock Throw", "Harden", "Tackle"]
    },
    {
        "name": "Ember Spirit",
        "element": "Fire 🔥",
        "rarity": "Common",
        "moves": ["Burn", "Scratch", "Smoke Screen"]
    },
    {
        "name": "Bubble Fish",
        "element": "Water 💧",
        "rarity": "Common",
        "moves": ["Bubble Beam", "Splash", "Tail Whip"]
    },

    # --- RARE (30%) ---
    {
        "name": "Shadow Wolf",
        "element": "Dark 🌑",
        "rarity": "Rare",
        "moves": ["Bite", "Howl", "Shadow Sneak"]
    },
    {
        "name": "Volt Fox",
        "element": "Thunder ⚡",
        "rarity": "Rare",
        "moves": ["Spark", "Quick Attack", "Thunder Shock"]
    },

    # --- EPIC (9%) ---
    {
        "name": "Inferno Knight",
        "element": "Fire 🔥",
        "rarity": "Epic",
        "moves": ["Flame Wheel", "Slash", "Inferno"]
    },
    {
        "name": "Crystal Serpent",
        "element": "Ice ❄️",
        "rarity": "Epic",
        "moves": ["Ice Fang", "Wrap", "Blizzard"]
    },

    # --- LEGENDARY (1%) ---
    {
        "name": "Celestial Dragon",
        "element": "Light ✨",
        "rarity": "Legendary",
        "moves": ["Dragon Breath", "Light Beam", "Hyper Beam"]
    },
    
    # --- MYTHIC (0.5%) ---
    {
        "name": "Void Titan",
        "element": "Dark 🌑",
        "rarity": "Mythic",
        "moves": ["Black Hole", "Crush", "Obliterate"]
    }
]
