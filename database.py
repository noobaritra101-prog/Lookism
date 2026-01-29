import sqlite3
import json
from config import logger, user_configs, DEFAULT_LIST, DEFAULT_INTERVAL

# Connect with check_same_thread=False
conn = sqlite3.connect('hexabot.db', check_same_thread=False)
cursor = conn.cursor()

def init_db():
    # Added: schedule_time (TEXT) and schedule_active (INT)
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
                       interval REAL DEFAULT 2.5,
                       schedule_time TEXT DEFAULT NULL,
                       schedule_active INTEGER DEFAULT 0)''')
    
    # Settings table (unused now but kept for legacy compatibility)
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings 
                      (key TEXT PRIMARY KEY, value TEXT)''')
    
    # Migrations (Add columns if they don't exist from previous version)
    try: cursor.execute("ALTER TABLE users ADD COLUMN interval REAL DEFAULT 2.5")
    except: pass
    try: cursor.execute("ALTER TABLE users ADD COLUMN schedule_time TEXT DEFAULT NULL")
    except: pass
    try: cursor.execute("ALTER TABLE users ADD COLUMN schedule_active INTEGER DEFAULT 0")
    except: pass
    
    conn.commit()

def load_users():
    """Loads users and their schedules into memory."""
    cursor.execute("SELECT * FROM users")
    rows = cursor.fetchall()
    cols = [description[0] for description in cursor.description]
    
    loaded_data = []
    for row in rows:
        data = dict(zip(cols, row))
        uid = data['user_id']
        try: current_list = json.loads(data['poke_list'])
        except: current_list = DEFAULT_LIST
        
        user_configs[uid] = {
            'list': current_list, 
            'ball': data['ball'], 
            'hunting': False, 
            'mode': 'STOPPED',
            'interval': data.get('interval', DEFAULT_INTERVAL),
            # Load Schedule Data
            'schedule_time': data.get('schedule_time'), # e.g., "10:00 AM"
            'schedule_active': data.get('schedule_active', 0) == 1,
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

def update_schedule(user_id, time_str, active):
    """Updates the schedule in DB."""
    active_int = 1 if active else 0
    cursor.execute("UPDATE users SET schedule_time = ?, schedule_active = ? WHERE user_id = ?", 
                   (time_str, active_int, user_id))
    conn.commit()
    # Update memory
    if user_id in user_configs:
        user_configs[user_id]['schedule_time'] = time_str
        user_configs[user_id]['schedule_active'] = active

def update_db_interval(user_id, interval):
    cursor.execute("UPDATE users SET interval = ? WHERE user_id = ?", (interval, user_id))
    conn.commit()

def update_stat(user_id, column):
    if column not in ['total_matched', 'total_caught', 'total_fled', 'total_shiny']: return
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    if user_id in user_configs:
        user_configs[user_id]['stats'][column] += 1

init_db()
