import logging
import os
from datetime import timedelta, timezone
from telethon import TelegramClient

# --- CONFIGURATION ---
# SECURITY NOTE: It is best practice to load these from an environment variable
# or a separate .env file to avoid leaking credentials when sharing code.
# You can use os.getenv('API_ID') if you set them in your system.

API_ID = int(os.getenv('API_ID', 26759620)) # Defaults kept for now, but PLEASE change
API_HASH = os.getenv('API_HASH', 'e5c2cfff7011b7fee949ed8293bafde8')
BOT_TOKEN = os.getenv('BOT_TOKEN', '8099194577:AAEbWefIon2GS0f6xLSFietyaJuE3nxyw2g')
OWNER_ID = int(os.getenv('OWNER_ID', 5716292610))

HEXA_ID = "HeXamonbot"
LOG_FILE = "safari_bot.log"
IST = timezone(timedelta(hours=5, minutes=30))

# --- DEFAULTS ---
DEFAULT_INTERVAL = 2.5  # Seconds between hunts
DEFAULT_LIST = ["Mewtwo","Lugia","Ho-Oh","Celebi","Latias","Latios",
  "Kyogre","Groudon","Rayquaza","Jirachi","Deoxys","Dialga","Palkia",
  "Regigigas","Giratina","Cresselia",
  "Darkrai","Shaymin","Arceus",
  "Victini","Reshiram","Zekrom","Kyurem",
  "Keldeo","Genesect",
  "Xerneas","Yveltal","Zygarde","Hoopa","Cosmog","Cosmoem","Solgaleo",
  "Lunala","Necrozma","Magearna","Marshadow","Zeraora","Meltan","Melmetal",
  "Zacian","Zamazenta","Eternatus","Kubfu","Urshifu","Glastrier","Spectrier","Calyrex",
  "Enamorus"]

# --- GLOBAL STATE ---
# Stores active client objects: {user_id: TelegramClient}
user_clients = {}

# Stores user settings in memory: {user_id: { 'hunting': False, 'interval': 2.5 ... }}
user_configs = {}

# Stores asyncio tasks
user_tasks = {}

# Scheduler State
scheduler_settings = {
    'active': False,
    'start_time': "10:00 AM",
    'last_reset': None,
    'last_auto_start': None
}

# --- LOGGING ---
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SafariBot")

