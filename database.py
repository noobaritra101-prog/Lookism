import aiosqlite
from datetime import datetime

from config import DB_PATH, CHAR_ID_PREFIX


STARTING_WON = 500


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                starter TEXT,
                won INTEGER DEFAULT 500,
                last_daily TEXT,
                joined_at TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS images (
                key TEXT PRIMARY KEY,
                file_id TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS characters (
                char_id TEXT PRIMARY KEY,
                name TEXT,
                file_id TEXT,
                uploaded_by INTEGER,
                uploaded_by_name TEXT,
                rarity TEXT,
                channel_message_id INTEGER,
                created_at TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS guess_wins (
                user_id INTEGER,
                day TEXT,
                wins INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, day)
            )
            """
        )
        # migrations for DBs created before these columns existed
        async with db.execute("PRAGMA table_info(users)") as cur:
            columns = [row[1] async for row in cur]
        if "won" not in columns:
            await db.execute(f"ALTER TABLE users ADD COLUMN won INTEGER DEFAULT {STARTING_WON}")
        if "last_daily" not in columns:
            await db.execute("ALTER TABLE users ADD COLUMN last_daily TEXT")

        async with db.execute("PRAGMA table_info(characters)") as cur:
            char_columns = [row[1] async for row in cur]
        if "uploaded_by_name" not in char_columns:
            await db.execute("ALTER TABLE characters ADD COLUMN uploaded_by_name TEXT")
        if "rarity" not in char_columns:
            await db.execute("ALTER TABLE characters ADD COLUMN rarity TEXT")
        if "stats" not in char_columns:
            await db.execute("ALTER TABLE characters ADD COLUMN stats TEXT")

        # migrate old rarity shorthand codes to the new ones
        await db.execute("UPDATE characters SET rarity = 'N' WHERE rarity = 'C'")
        await db.execute("UPDATE characters SET rarity = 'A' WHERE rarity = 'L'")

        await db.commit()


async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            return await cur.fetchone()


async def add_user(user_id: int, username: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, starter, won, joined_at) VALUES (?, ?, NULL, ?, ?)",
            (user_id, username, STARTING_WON, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def set_starter(user_id: int, character_key: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET starter = ? WHERE user_id = ?",
            (character_key, user_id),
        )
        await db.commit()


async def has_starter(user_id: int) -> bool:
    user = await get_user(user_id)
    return bool(user and user["starter"])


async def get_won(user_id: int) -> int:
    user = await get_user(user_id)
    return user["won"] if user else 0


async def add_won(user_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET won = won + ? WHERE user_id = ?",
            (amount, user_id),
        )
        await db.commit()


async def get_last_daily(user_id: int):
    user = await get_user(user_id)
    return user["last_daily"] if user else None


async def set_last_daily(user_id: int, timestamp: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET last_daily = ? WHERE user_id = ?",
            (timestamp, user_id),
        )
        await db.commit()


async def get_image(key: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT file_id FROM images WHERE key = ?", (key,)) as cur:
            row = await cur.fetchone()
            return row["file_id"] if row else None


async def set_image(key: str, file_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO images (key, file_id) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET file_id = excluded.file_id
            """,
            (key, file_id),
        )
        await db.commit()


# ---------- character database ----------

async def generate_char_id() -> str:
    """Next sequential ID, e.g. LKM01, LKM02, ... based on the highest existing number."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT char_id FROM characters") as cur:
            rows = await cur.fetchall()

    max_num = 0
    for (char_id,) in rows:
        suffix = char_id[len(CHAR_ID_PREFIX):]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))

    return f"{CHAR_ID_PREFIX}{max_num + 1:02d}"


async def add_character(
    char_id: str,
    name: str,
    file_id: str,
    uploaded_by: int,
    uploaded_by_name: str,
    rarity: str,
    channel_message_id: int,
):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO characters
                (char_id, name, file_id, uploaded_by, uploaded_by_name, rarity, channel_message_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                char_id,
                name,
                file_id,
                uploaded_by,
                uploaded_by_name,
                rarity,
                channel_message_id,
                datetime.utcnow().isoformat(),
            ),
        )
        await db.commit()


async def get_character(char_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM characters WHERE char_id = ?", (char_id,)) as cur:
            return await cur.fetchone()


async def update_character_name(char_id: str, new_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE characters SET name = ? WHERE char_id = ?",
            (new_name, char_id),
        )
        await db.commit()


async def update_character_rarity(char_id: str, rarity: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE characters SET rarity = ? WHERE char_id = ?",
            (rarity, char_id),
        )
        await db.commit()


async def update_character_image(char_id: str, new_file_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE characters SET file_id = ? WHERE char_id = ?",
            (new_file_id, char_id),
        )
        await db.commit()


async def delete_character(char_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM characters WHERE char_id = ?", (char_id,))
        await db.commit()


async def find_character_by_name(name: str):
    """Look up a character by name for /data. Tries an exact (case-insensitive)
    match first, then falls back to a partial match if nothing exact is found."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM characters WHERE LOWER(name) = LOWER(?) LIMIT 1", (name,)
        ) as cur:
            row = await cur.fetchone()
        if row:
            return row

        async with db.execute(
            "SELECT * FROM characters WHERE LOWER(name) LIKE LOWER(?) LIMIT 1", (f"%{name}%",)
        ) as cur:
            return await cur.fetchone()


async def list_characters():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM characters ORDER BY char_id") as cur:
            return await cur.fetchall()


async def list_characters_by_rarity(rarity: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM characters WHERE rarity = ? ORDER BY char_id", (rarity,)
        ) as cur:
            return await cur.fetchall()


async def get_random_character():
    """One random character for the /guess game."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM characters ORDER BY RANDOM() LIMIT 1") as cur:
            return await cur.fetchone()


# ---------- /guess daily limit ----------

def _today() -> str:
    return datetime.utcnow().date().isoformat()


async def get_guess_wins_today(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT wins FROM guess_wins WHERE user_id = ? AND day = ?", (user_id, _today())
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0


async def add_guess_win(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO guess_wins (user_id, day, wins) VALUES (?, ?, 1)
            ON CONFLICT(user_id, day) DO UPDATE SET wins = wins + 1
            """,
            (user_id, _today()),
        )
        # keep the table small: drop rows older than today
        await db.execute("DELETE FROM guess_wins WHERE day < ?", (_today(),))
        await db.commit()


async def set_character_stats(char_id: str, stats_csv: str):
    """stats_csv: seven comma-separated values 0-3 (Power..Presence) used by /dbattle."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE characters SET stats = ? WHERE char_id = ?", (stats_csv, char_id))
        await db.commit()
             
