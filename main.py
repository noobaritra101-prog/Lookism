import asyncio
import logging
from datetime import datetime
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import FSInputFile

from config import BOT_TOKEN, DB_PATH, DB_BACKUP_GROUP_ID, DB_BACKUP_INTERVAL_MINUTES
from database import init_db
import handlers


async def restore_db_from_backup(bot: Bot):
    """On startup, pull the last backup (the group's pinned document) back down
    so the bot keeps working even if local disk storage doesn't persist."""
    try:
        chat = await bot.get_chat(DB_BACKUP_GROUP_ID)
        pinned = chat.pinned_message
        if pinned and pinned.document:
            file_info = await bot.get_file(pinned.document.file_id)
            await bot.download_file(file_info.file_path, destination=DB_PATH)
            logging.info("Database restored from the backup group's pinned message.")
            return pinned.message_id
    except Exception as e:
        logging.warning(f"Could not restore database from backup group: {e}")
    return None


async def backup_loop(bot: Bot, last_message_id: Optional[int]):
    """Every DB_BACKUP_INTERVAL_MINUTES: upload + pin the current DB file,
    then delete whichever backup was pinned before it."""
    interval_seconds = DB_BACKUP_INTERVAL_MINUTES * 60

    while True:
        try:
            caption = f"Database backup — {datetime.utcnow():%Y-%m-%d %H:%M} UTC"
            sent = await bot.send_document(
                chat_id=DB_BACKUP_GROUP_ID,
                document=FSInputFile(DB_PATH),
                caption=caption,
            )
            await bot.pin_chat_message(
                chat_id=DB_BACKUP_GROUP_ID,
                message_id=sent.message_id,
                disable_notification=True,
            )

            if last_message_id:
                try:
                    await bot.delete_message(chat_id=DB_BACKUP_GROUP_ID, message_id=last_message_id)
                except Exception:
                    pass  # old backup may already be gone

            last_message_id = sent.message_id
            logging.info("Database backed up and pinned.")
        except Exception as e:
            logging.error(f"Database backup failed: {e}")

        await asyncio.sleep(interval_seconds)


async def main():
    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    dp.include_router(handlers.router)

    last_message_id = await restore_db_from_backup(bot)
    await init_db()

    asyncio.create_task(backup_loop(bot, last_message_id))

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
