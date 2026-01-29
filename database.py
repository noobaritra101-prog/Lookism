import sqlite3
import json
from config import logger, user_configs, DEFAULT_LIST, DEFAULT_INTERVAL

# Connect to the database
# check_same_thread=False is required because we access this from multiple async tasks
conn = sqlite3.connect('hexabot.db', check_same_thread=False)
cursor = conn.cursor()

def init_db():
    """Initializes the database tables and runs migrations if needed."""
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
    
    # Settings table (legacy support)
    cursor.execute('''CREATE TABLE IF NOT EXISTS settings 
                      (key TEXT PRIMARY KEY, value TEXT)''')
    
    # --- MIGRATIONS ---
    # These ensure old database files get the new columns without deleting data
    try: cursor.execute("ALTER TABLE users ADD COLUMN interval REAL DEFAULT 2.5")
    except: pass
    
    try: cursor.execute("ALTER TABLE users ADD COLUMN schedule_time TEXT DEFAULT NULL")
    except: pass
    
    try: cursor.execute("ALTER TABLE users ADD COLUMN schedule_active INTEGER DEFAULT 0")
    except: pass
    
    conn.commit()

def load_users():
    """Loads all users from the database into the memory dictionary."""
    cursor.execute("SELECT * FROM users")
    rows = cursor.fetchall()
    
    # Get column names dynamically to handle schema changes gracefully
    cols = [description[0] for description in cursor.description]
    
    loaded_data = []
    for row in rows:
        data = dict(zip(cols, row))
        uid = data['user_id']
        
        # safely parse the pokemon list
        try: current_list = json.loads(data['poke_list'])
        except: current_list = DEFAULT_LIST
        
        # Populate the global user_configs dictionary
        user_configs[uid] = {
            'list': current_list, 
            'ball': data['ball'], 
            'hunting': False, 
            'mode': 'STOPPED',
            'interval': data.get('interval', DEFAULT_INTERVAL),
            'schedule_time': data.get('schedule_time'),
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
    """Updates the schedule time and active status."""
    active_int = 1 if active else 0
    cursor.execute("UPDATE users SET schedule_time = ?, schedule_active = ? WHERE user_id = ?", 
                   (time_str, active_int, user_id))
    conn.commit()
    
    # Update memory immediately
    if user_id in user_configs:
        user_configs[user_id]['schedule_time'] = time_str
        user_configs[user_id]['schedule_active'] = active

def update_db_interval(user_id, interval):
    """Updates the hunt interval in the database."""
    cursor.execute("UPDATE users SET interval = ? WHERE user_id = ?", (interval, user_id))
    conn.commit()

def update_stat(user_id, column):
    """Increments a specific statistic by 1."""
    if column not in ['total_matched', 'total_caught', 'total_fled', 'total_shiny']: return
    
    cursor.execute(f"UPDATE users SET {column} = {column} + 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    
    # Update memory
    if user_id in user_configs:
        user_configs[user_id]['stats'][column] += 1

def reset_daily_stats():
    """
    Called by the scheduler at 5 AM.
    Currently, your database only tracks TOTAL stats, so this function is a placeholder.
    If you want daily stats, we would need to add 'daily_caught' columns to the DB.
    """
    # Placeholder: currently does nothing to prevent the bot from crashing
    pass

# Initialize DB on import
init_db()

