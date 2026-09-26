import os

# Put your bot token here or set it as an environment variable named BOT_TOKEN
BOT_TOKEN = os.getenv("BOT_TOKEN", "8912786516:AAEkgQdftDQUHjKLKnx7pwceDFRtVQbrTQU")

OWNER_ID = 5716292610
MODERATOR_IDS = [1243698238, 7964904329,5642508507]


def is_admin(user_id: int) -> bool:
    """Owner + moderators are treated as admins for commands like /upload."""
    return user_id == OWNER_ID or user_id in MODERATOR_IDS


# TODO: replace with your real group invite link
MAIN_GROUP_LINK = "https://t.me/your_group_link"

BOT_LINK = "https://t.me/aLookism_bot"
BOT_USERNAME = "aLookism_bot"  # without @, used to check a user's bio

DAILY_REWARD = 100
DAILY_BIO_BONUS = 100
DAILY_COOLDOWN_HOURS = 24

# Character database group/channel — every uploaded character is posted here
CHAR_CHANNEL = -1004377398949
CHAR_ID_PREFIX = "LKM"

# Rarity tiers: shorthand letter (used in /up and /edit) -> display label
RARITIES = {
    "C": "⟐ Common",
    "L": "⟒ Legendary",
    "P": "✥ Pinnacle",
    "T": "✵ Transcended",
}

# Database backup group — the bot must be a member (with pin rights) here.
# NOTE: if this is a supergroup, Telegram IDs usually look like -100XXXXXXXXXX.
# If -3000061838 below doesn't work, try -1003000061838 instead.
DB_BACKUP_GROUP_ID = -1003000061838
DB_BACKUP_INTERVAL_MINUTES = 20

DB_PATH = "lookism.db"

# Starter characters: internal_key -> display name
STARTERS = {
    "daniel": "Daniel Park",
    "jake": "Jake Kim",
    "johan": "Johan Seong",
}
