import sqlite3
import json
from config import logger, user_configs, DEFAULT_LIST, DEFAULT_INTERVAL

# Connect with check_same_thread=False to allow async access
conn = sqlite3.connect('hexabot.db', check_same_thread=False)
cursor = conn.cursor()

def init_db():
    # User Data (Added 'interval' column)
    cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                      (user_id INTEGER PRIMARY KEY, 
                       session TEXT, 
                       poke_list TEXT, 
                       ball TEXT,
                       total_matched INTEGER DEFAULT 0,
                       total_caught INTEGER DEFAULT 0,
                       total_fled INTEGER DEFAULT 0,
                       total_shiny INTEGER DEFAULT 0,
                       start_time TEXT,
                       notification_status INTEGER DEFAULT 0,
                       group_id INTEGER DEFAULT 0,
                       interval REAL DEFAULT 2.5)''') # Added interval column
    
    # Settings
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings 
                      (key TEXT PRIMARY KEY, value TEXT)''')
    
    # Migration check (if updating old DB)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN interval REAL DEFAULT 2.5")
    except sqlite3.OperationalError:
        pass # Column likely exists
    
    conn.commit()

def load_users():
    """Loads users from DB into memory on startup."""
    cursor.execute("SELECT * FROM users")
    rows = cursor.fetchall()
    cols = [description[0] for description in cursor.description]
    
    loaded_data = []
    for row in rows:
        data = dict(zip(cols, row))
        uid = data['user_id']
        try: current_list = json.loads(data['poke_list'])
        except: current_list = DEFAULT_LIST
        
        # Populate memory config
        user_configs[uid] = {
            'list': current_list, 
            'ball': data['ball'], 
            'hunting': False, 
            'mode': 'STOPPED',
            'interval': data.get('interval', DEFAULT_INTERVAL),
            'stats': {
                'total_caught': data['total_caught'], 
                'total_fled': data['total_fled'], 
                'total_matched': data['total_matched'],
                'total_shiny': data.get('total_shiny', 0)
            }, 
            'notification_status': data['notification_status'], 
            'group_id': data['group_id']
        }
        loaded_data.append(data)
    return loaded_data

def update_db_interval(user_id, interval):
    cursor.execute("UPDATE users SET interval = ? WHERE user_id = ?", (interval, user_id))
    conn.commit()

def update_stat(user_id, column):
    if column not in ['total_matched', 'total_caught', 'total_fled', 'total_shiny']: return
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    if user_id in user_configs:
        user_configs[user_id]['stats'][column] += 1

def reset_daily_stats():
    cursor.execute("UPDATE users SET total_matched=0, total_caught=0, total_fled=0, total_shiny=0")
    conn.commit()
    for uid in user_configs:
        user_configs[uid]['stats'] = {k: 0 for k in user_configs[uid]['stats']}
    logger.info("[MAINTENANCE] Daily stats reset complete.")

# Initialize immediately
init_db()
