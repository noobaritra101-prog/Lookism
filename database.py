import aiosqlite
from datetime import datetime

from config import DB_PATH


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
        # migrations for DBs created before these columns existed
        async with db.execute("PRAGMA table_info(users)") as cur:
            columns = [row[1] async for row in cur]
        if "won" not in columns:
            await db.execute(f"ALTER TABLE users ADD COLUMN won INTEGER DEFAULT {STARTING_WON}")
        if "last_daily" not in columns:
            await db.execute("ALTER TABLE users ADD COLUMN last_daily TEXT")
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