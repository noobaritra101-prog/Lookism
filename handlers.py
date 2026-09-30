import asyncio
import difflib
import html
import random
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    Message,
    CallbackQuery,
    InputMediaPhoto,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)

import char_info
import config as _config
import database as db
from config import (
    STARTERS,
    MAIN_GROUP_LINK,
    BOT_LINK,
    BOT_USERNAME,
    DAILY_REWARD,
    DAILY_BIO_BONUS,
    DAILY_COOLDOWN_HOURS,
    CHAR_CHANNEL,
    RARITIES,
    DB_PATH,
    DB_BACKUP_GROUP_ID,
    is_admin,
)

router = Router()


class EditStates(StatesGroup):
    waiting_name = State()
    waiting_image = State()
    waiting_rarity = State()


def character_caption(name: str, char_id: str, rarity_display: str, uploader_display: str) -> str:
    return (
        f"<b>Name :</b> {name}\n"
        f"<b>ID :</b> {char_id}\n"
        f"<b>Rarity :</b> {rarity_display}\n"
        f"<b>Uploaded by :</b> {uploader_display}"
    )


def edit_menu_keyboard(char_id: str, locked_user_id: int) -> InlineKeyboardMarkup:
    # locked_user_id is embedded in every callback so only the admin who ran
    # /edit can use these buttons — anyone else tapping them gets rejected.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Edit Name", callback_data=f"editname:{char_id}:{locked_user_id}"),
                InlineKeyboardButton(text="🖼 Edit Image", callback_data=f"editimg:{char_id}:{locked_user_id}"),
            ],
            [InlineKeyboardButton(text="🏷 Edit Rarity", callback_data=f"editrarity:{char_id}:{locked_user_id}")],
            [InlineKeyboardButton(text="❌ Cancel", callback_data=f"editcancel:{char_id}:{locked_user_id}")],
        ]
    )


def welcome_text(mention: str) -> str:
    return (
        f"Hey {mention}\n\n"
        f'<b>Welcome to <a href="{BOT_LINK}">Lookism: WarZone</a></b>\n\n'
        "• Build your team\n"
        "• Fight your way to the top\n\n"
        "<b>The Warzone awaits.</b>"
    )

CHOOSE_TEXT = (
    "<b>Choose your Starter 😉\n\n"
    "• Daniel Park\n"
    "• Jake Kim\n"
    "• Johan Seong</b>"
)

VALID_UPLOAD_KEYS = {
    "start": "start image",
    "choose": "character choose image",
    "dbattle": "/dbattle challenge image (also used for accept/reject)",
}


def upload_queries_text() -> str:
    return "\n".join(f"• <b>{key}</b> — {label}" for key, label in VALID_UPLOAD_KEYS.items())


# ---------- keyboards ----------

def main_menu_keyboard(starter_chosen: bool) -> InlineKeyboardMarkup:
    rows = []
    if not starter_chosen:
        rows.append([InlineKeyboardButton(text="Choose Your Starter", callback_data="choose_starter")])
    rows.append([InlineKeyboardButton(text="Join Main Group", url=MAIN_GROUP_LINK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def starter_selection_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(text="Daniel Park", callback_data="starter:daniel"),
            InlineKeyboardButton(text="Jake Kim", callback_data="starter:jake"),
        ],
        [
            InlineKeyboardButton(text="Johan Seong", callback_data="starter:johan"),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def start_in_dm_keyboard(bot_username: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Start in DM", url=f"https://t.me/{bot_username}?start=start")]
        ]
    )


# ---------- /start flow ----------

@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot):
    # Group chats: redirect to DM, bot does not play out here
    if message.chat.type != "private":
        me = await bot.get_me()
        await message.reply(
            "Please start the bot in DM to play.",
            reply_markup=start_in_dm_keyboard(me.username),
        )
        return

    await db.add_user(message.from_user.id, message.from_user.username or "")
    starter_chosen = await db.has_starter(message.from_user.id)

    mention = f'<a href="tg://user?id={message.from_user.id}">{message.from_user.full_name}</a>'
    text = welcome_text(mention)

    keyboard = main_menu_keyboard(starter_chosen)
    start_image = await db.get_image("start")

    if start_image:
        await message.answer_photo(photo=start_image, caption=text, reply_markup=keyboard)
    else:
        await message.answer(text, reply_markup=keyboard)


@router.callback_query(F.data == "choose_starter")
async def choose_starter(callback: CallbackQuery):
    # Safety check: never show the picker again once a starter is set
    if await db.has_starter(callback.from_user.id):
        await callback.answer("You've already chosen your starter!", show_alert=True)
        return

    choose_image = await db.get_image("choose")
    keyboard = starter_selection_keyboard()

    if choose_image:
        try:
            await callback.message.edit_media(
                media=InputMediaPhoto(media=choose_image, caption=CHOOSE_TEXT),
                reply_markup=keyboard,
            )
        except Exception:
            # Original message had no photo (no start image configured yet)
            await callback.message.answer_photo(photo=choose_image, caption=CHOOSE_TEXT, reply_markup=keyboard)
    else:
        try:
            await callback.message.edit_text(CHOOSE_TEXT, reply_markup=keyboard)
        except Exception:
            await callback.message.answer(CHOOSE_TEXT, reply_markup=keyboard)

    await callback.answer()


@router.callback_query(F.data.startswith("starter:"))
async def pick_starter(callback: CallbackQuery):
    if await db.has_starter(callback.from_user.id):
        await callback.answer("You've already chosen your starter!", show_alert=True)
        return

    character_key = callback.data.split(":", 1)[1]
    character_name = STARTERS.get(character_key)
    if not character_name:
        await callback.answer("Unknown character.", show_alert=True)
        return

    await db.set_starter(callback.from_user.id, character_key)

    confirm_text = (
        f"<b>{character_name} has joined your team!</b>\n\n"
        "Use /start to return to the Warzone menu."
    )

    try:
        await callback.message.edit_caption(caption=confirm_text)
    except Exception:
        try:
            await callback.message.edit_text(confirm_text)
        except Exception:
            await callback.message.answer(confirm_text)

    await callback.answer(f"You chose {character_name}!")


# ---------- /upload (owner/moderator only) ----------

@router.message(Command("upload"))
async def cmd_upload(message: Message):
    if not is_admin(message.from_user.id):
        return  # silently ignore non-admins

    parts = (message.text or message.caption or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.reply(
            "Usage: send/reply to a photo with <code>/upload &lt;query&gt;</code>\n\n"
            "Available queries:\n" + upload_queries_text()
        )
        return

    query = parts[1].strip().lower().replace(" ", "_")  # "dbattle" query
    if query not in VALID_UPLOAD_KEYS:
        await message.reply(
            "Unknown query. Available queries:\n" + upload_queries_text()
        )
        return

    photo = None
    if message.photo:
        photo = message.photo[-1]
    elif message.reply_to_message and message.reply_to_message.photo:
        photo = message.reply_to_message.photo[-1]

    if not photo:
        await message.reply("Please attach a photo, or reply to a photo, with this command.")
        return

    await db.set_image(query, photo.file_id)
    await message.reply(f"✅ Image for <b>{VALID_UPLOAD_KEYS[query]}</b> has been updated.")


# ---------- /myfighter ----------

@router.message(Command("myfighter"))
async def cmd_myfighter(message: Message):
    user = await db.get_user(message.from_user.id)
    if not user or not user["starter"]:
        await message.reply("You haven't chosen a starter yet. Use /start to pick one.")
        return

    character_name = STARTERS.get(user["starter"], user["starter"])
    await message.reply(f"<b>{character_name}</b>")


# ---------- /mywons ----------

@router.message(Command("mywons"))
async def cmd_mywons(message: Message):
    user = await db.get_user(message.from_user.id)
    if not user:
        await message.reply("Use /start first.")
        return

    won = user["won"]
    await message.reply(f"<b>You Wons (\u20a9) : {won} \u20a9</b>")


# ---------- /data ----------

def data_caption(name: str, rarity_display: str) -> str:
    return (
        f"<b>Name :</b> {name}\n"
        f"<b>Level :</b> 1\n"
        f"<b>Rarity :</b> {rarity_display}\n"
        f"<b>Character Fragments :</b> 0"
    )


def data_keyboard(char_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Info", callback_data=f"data_info:{char_id}"),
                InlineKeyboardButton(text="Moves", callback_data=f"data_moves:{char_id}"),
            ],
            [
                InlineKeyboardButton(text="Stats", callback_data=f"data_stats:{char_id}"),
                InlineKeyboardButton(text="Level Up", callback_data=f"data_levelup:{char_id}"),
            ],
        ]
    )


@router.message(Command("data"))
async def cmd_data(message: Message):
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("Usage: <code>/data &lt;character name&gt;</code>")
        return

    name_query = parts[1].strip()
    character = await db.find_character_by_name(name_query)
    if not character:
        await message.reply(f"No character found matching <b>{name_query}</b>.")
        return

    rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
    caption = data_caption(character["name"], rarity_display)

    await message.answer_photo(
        photo=character["file_id"],
        caption=caption,
        reply_markup=data_keyboard(character["char_id"]),
    )


@router.callback_query(F.data.startswith("data_info:"))
async def data_info(callback: CallbackQuery):
    char_id = callback.data.split(":", 1)[1]
    character = await db.get_character(char_id)
    if not character:
        await callback.answer("That character no longer exists.", show_alert=True)
        return

    rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
    caption = data_caption(character["name"], rarity_display)
    try:
        await callback.message.edit_caption(caption=caption, reply_markup=data_keyboard(char_id))
    except Exception:
        pass  # caption already showing this
    await callback.answer()


DATA_UNAVAILABLE_LABELS = {
    "data_moves": "Moves",
    "data_stats": "Stats",
    "data_levelup": "Level Up",
}


@router.callback_query(F.data.startswith(("data_moves:", "data_stats:", "data_levelup:")))
async def data_unavailable(callback: CallbackQuery):
    prefix, char_id = callback.data.split(":", 1)
    label = DATA_UNAVAILABLE_LABELS[prefix]
    try:
        await callback.message.edit_caption(
            caption=f"<b>{label} — Not available yet.</b>",
            reply_markup=data_keyboard(char_id),
        )
    except Exception:
        pass  # caption already showing this
    await callback.answer()


# ---------- /daily ----------

@router.message(Command("daily"))
async def cmd_daily(message: Message, bot: Bot):
    user_id = message.from_user.id
    user = await db.get_user(user_id)
    if not user:
        await message.reply("Use /start first.")
        return

    now = datetime.utcnow()

    # Spam limit: one claim per DAILY_COOLDOWN_HOURS
    last_daily_raw = user["last_daily"]
    if last_daily_raw:
        last_daily = datetime.fromisoformat(last_daily_raw)
        elapsed = now - last_daily
        cooldown = timedelta(hours=DAILY_COOLDOWN_HOURS)
        if elapsed < cooldown:
            remaining = cooldown - elapsed
            hours, remainder = divmod(int(remaining.total_seconds()), 3600)
            minutes = remainder // 60
            await message.reply(
                f"⏳ You've already claimed today's reward.\n"
                f"Come back in <b>{hours}h {minutes}m</b>."
            )
            return

    reward = DAILY_REWARD
    bio_bonus = False

    # Bonus check: bot username in the user's bio
    try:
        chat = await bot.get_chat(user_id)
        bio = (getattr(chat, "bio", None) or "").lower()
        if BOT_USERNAME.lower() in bio:
            reward += DAILY_BIO_BONUS
            bio_bonus = True
    except Exception:
        pass  # bio not accessible, just skip the bonus

    await db.add_won(user_id, reward)
    await db.set_last_daily(user_id, now.isoformat())

    text = f"<b>Daily Reward Claimed!</b>\n\nYou received <b>{DAILY_REWARD} \u20a9</b>"
    if bio_bonus:
        text += f"\n+ <b>{DAILY_BIO_BONUS} \u20a9</b> bonus for having @{BOT_USERNAME} in your bio!"
    text += f"\n\nTotal: <b>{reward} \u20a9</b>"
    if not bio_bonus:
        text += f"\n\n<i>Note: add @{BOT_USERNAME} to your bio to get {DAILY_BIO_BONUS} \u20a9 more next time.</i>"

    await message.reply(text)


# ---------- /up (owner/moderator only) — upload a character to the database ----------

@router.message(Command("up"))
async def cmd_up(message: Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    photo = None
    if message.photo:
        photo = message.photo[-1]
    elif message.reply_to_message and message.reply_to_message.photo:
        photo = message.reply_to_message.photo[-1]

    if not photo:
        await message.reply(
            "Please <b>reply to the character's photo</b> with this command "
            "(or send the photo with <code>/up character name | rarity</code> as its caption)."
        )
        return

    raw_text = (message.text or message.caption or "")
    # Normalize keyboard/autocorrect lookalikes for "|" so the split doesn't silently fail
    for lookalike in ("｜", "¦", "‖", "∣", "丨"):
        raw_text = raw_text.replace(lookalike, "|")

    parts = raw_text.split(maxsplit=1)
    if len(parts) < 2 or "|" not in parts[1]:
        rarity_list = "\n".join(f"• <b>{k}</b> — {v}" for k, v in RARITIES.items())
        await message.reply(
            "Usage:\n"
            "<code>/up character name | rarity</code>\n\n"
            f"Rarity codes:\n{rarity_list}\n\n"
            f"I received: <code>{raw_text}</code>"
        )
        return

    name_part, rarity_part = parts[1].split("|", 1)
    name = name_part.strip()
    rarity_code = rarity_part.strip().upper()

    if not name or rarity_code not in RARITIES:
        rarity_list = "\n".join(f"• <b>{k}</b> — {v}" for k, v in RARITIES.items())
        await message.reply(
            "Invalid format. Usage:\n"
            "<code>/up character name | rarity</code>\n\n"
            f"Rarity codes:\n{rarity_list}\n\n"
            f"I received: <code>{raw_text}</code>"
        )
        return

    rarity_display = RARITIES[rarity_code]

    char_id = await db.generate_char_id()
    uploader_display = f'<a href="tg://user?id={message.from_user.id}">{message.from_user.full_name}</a>'
    caption = character_caption(name, char_id, rarity_display, uploader_display)

    try:
        sent = await bot.send_photo(chat_id=CHAR_CHANNEL, photo=photo.file_id, caption=caption)
    except Exception as e:
        await message.reply(
            f"❌ Couldn't post to the character database group.\n"
            f"Error: <code>{e}</code>\n\n"
            "Make sure the bot is a member/admin there and CHAR_CHANNEL in config.py is correct."
        )
        return

    await db.add_character(
        char_id=char_id,
        name=name,
        file_id=photo.file_id,
        uploaded_by=message.from_user.id,
        uploaded_by_name=uploader_display,
        rarity=rarity_code,
        channel_message_id=sent.message_id,
    )

    await message.reply(
        f"✅ <b>{name}</b> uploaded with ID <b>{char_id}</b> — Rarity: <b>{rarity_display}</b>."
    )


# ---------- /edit (owner/moderator only) — smart edit: name and/or image ----------

@router.message(Command("edit"))
async def cmd_edit(message: Message):
    if not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("Usage: <code>/edit &lt;ID&gt;</code>")
        return

    char_id = parts[1].strip().upper()
    character = await db.get_character(char_id)
    if not character:
        await message.reply(f"No character found with ID <b>{char_id}</b>.")
        return

    rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
    text = (
        f"<b>{character['name']}</b>\n"
        f"ID : <b>{char_id}</b>\n"
        f"Rarity : <b>{rarity_display}</b>\n\n"
        "What would you like to edit?"
    )
    await message.answer_photo(
        photo=character["file_id"],
        caption=text,
        reply_markup=edit_menu_keyboard(char_id, message.from_user.id),
    )


def _check_edit_lock(callback: CallbackQuery) -> Optional[str]:
    """Parses 'prefix:char_id:locked_user_id' and returns char_id if this user is
    the one who ran /edit. Returns None (after answering the callback) if not."""
    _, char_id, locked_user_id = callback.data.split(":", 2)
    if callback.from_user.id != int(locked_user_id):
        return None
    return char_id


@router.callback_query(F.data.startswith("editname:"))
async def edit_name_start(callback: CallbackQuery, state: FSMContext):
    char_id = _check_edit_lock(callback)
    if char_id is None:
        await callback.answer("🔒 Only the person who ran /edit can use this.", show_alert=True)
        return
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return

    await state.update_data(char_id=char_id)
    await state.set_state(EditStates.waiting_name)
    await callback.message.reply(f"Send the new <b>name</b> for <b>{char_id}</b>.")
    await callback.answer()


@router.callback_query(F.data.startswith("editimg:"))
async def edit_image_start(callback: CallbackQuery, state: FSMContext):
    char_id = _check_edit_lock(callback)
    if char_id is None:
        await callback.answer("🔒 Only the person who ran /edit can use this.", show_alert=True)
        return
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return

    await state.update_data(char_id=char_id)
    await state.set_state(EditStates.waiting_image)
    await callback.message.reply(f"Send the new <b>image</b> for <b>{char_id}</b>.")
    await callback.answer()


@router.callback_query(F.data.startswith("editrarity:"))
async def edit_rarity_start(callback: CallbackQuery, state: FSMContext):
    char_id = _check_edit_lock(callback)
    if char_id is None:
        await callback.answer("🔒 Only the person who ran /edit can use this.", show_alert=True)
        return
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return

    await state.update_data(char_id=char_id)
    await state.set_state(EditStates.waiting_rarity)
    rarity_list = "\n".join(f"• <b>{k}</b> — {v}" for k, v in RARITIES.items())
    await callback.message.reply(
        f"Send the new <b>rarity code</b> for <b>{char_id}</b>:\n\n{rarity_list}"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("editcancel:"))
async def edit_cancel(callback: CallbackQuery, state: FSMContext):
    char_id = _check_edit_lock(callback)
    if char_id is None:
        await callback.answer("🔒 Only the person who ran /edit can use this.", show_alert=True)
        return

    await state.clear()
    try:
        await callback.message.delete()
    except Exception:
        pass  # message may already be gone
    await callback.answer("Cancelled.")


@router.message(StateFilter(EditStates.waiting_name), F.text)
async def edit_name_apply(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    char_id = data.get("char_id")
    character = await db.get_character(char_id)
    if not character:
        await message.reply("That character no longer exists.")
        await state.clear()
        return

    new_name = message.text.strip()
    await db.update_character_name(char_id, new_name)

    rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
    new_caption = character_caption(new_name, char_id, rarity_display, character["uploaded_by_name"])
    try:
        await bot.edit_message_caption(
            chat_id=CHAR_CHANNEL,
            message_id=character["channel_message_id"],
            caption=new_caption,
        )
    except Exception:
        pass  # channel post may already be gone/unchanged

    await message.reply(f"✅ Name updated to <b>{new_name}</b> for <b>{char_id}</b>.")
    await state.clear()


@router.message(StateFilter(EditStates.waiting_image), F.photo)
async def edit_image_apply(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    char_id = data.get("char_id")
    character = await db.get_character(char_id)
    if not character:
        await message.reply("That character no longer exists.")
        await state.clear()
        return

    new_file_id = message.photo[-1].file_id
    await db.update_character_image(char_id, new_file_id)

    rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
    caption = character_caption(character["name"], char_id, rarity_display, character["uploaded_by_name"])
    try:
        await bot.edit_message_media(
            chat_id=CHAR_CHANNEL,
            message_id=character["channel_message_id"],
            media=InputMediaPhoto(media=new_file_id, caption=caption),
        )
    except Exception:
        pass  # channel post may already be gone/unchanged

    await message.reply(f"✅ Image updated for <b>{char_id}</b>.")
    await state.clear()


@router.message(StateFilter(EditStates.waiting_rarity), F.text)
async def edit_rarity_apply(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    data = await state.get_data()
    char_id = data.get("char_id")
    character = await db.get_character(char_id)
    if not character:
        await message.reply("That character no longer exists.")
        await state.clear()
        return

    rarity_code = message.text.strip().upper()
    if rarity_code not in RARITIES:
        rarity_list = "\n".join(f"• <b>{k}</b> — {v}" for k, v in RARITIES.items())
        await message.reply(f"Invalid rarity code. Choose one:\n\n{rarity_list}")
        return

    await db.update_character_rarity(char_id, rarity_code)

    rarity_display = RARITIES[rarity_code]
    caption = character_caption(character["name"], char_id, rarity_display, character["uploaded_by_name"])
    try:
        await bot.edit_message_caption(
            chat_id=CHAR_CHANNEL,
            message_id=character["channel_message_id"],
            caption=caption,
        )
    except Exception:
        pass  # channel post may already be gone/unchanged

    await message.reply(f"✅ Rarity updated to <b>{rarity_display}</b> for <b>{char_id}</b>.")
    await state.clear()


# ---------- /rm (owner/moderator only) — remove a character everywhere ----------

@router.message(Command("rm"))
async def cmd_rm(message: Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2:
        await message.reply("Usage: <code>/rm &lt;ID&gt;</code>")
        return

    char_id = parts[1].strip().upper()
    character = await db.get_character(char_id)
    if not character:
        await message.reply(f"No character found with ID <b>{char_id}</b>.")
        return

    try:
        await bot.delete_message(chat_id=CHAR_CHANNEL, message_id=character["channel_message_id"])
    except Exception:
        pass  # channel post may already be gone

    await db.delete_character(char_id)
    await message.reply(f"🗑️ <b>{character['name']}</b> (<b>{char_id}</b>) has been removed.")


# ---------- /allup (owner/moderator only) — list uploaded characters by category ----------

ALLUP_PAGE_CHARS = 3800


async def build_allup_page(rarity_code: str, page: int):
    """Returns (text, page, total_pages) for one rarity category."""
    characters = await db.list_characters_by_rarity(rarity_code)
    rarity_display = RARITIES.get(rarity_code, rarity_code)
    header = f"<b>Uploaded Characters — {rarity_display}</b> ({len(characters)})\n\n"

    if not characters:
        return header + "<i>No characters in this category yet.</i>", 0, 1

    pages, chunk = [], ""
    for character in characters:
        line = f"<b>{character['char_id']}</b> — {html.escape(character['name'] or '')}\n"
        if len(chunk) + len(line) > ALLUP_PAGE_CHARS:
            pages.append(chunk)
            chunk = ""
        chunk += line
    if chunk:
        pages.append(chunk)

    page = max(0, min(page, len(pages) - 1))
    return header + pages[page], page, len(pages)


def allup_keyboard(active_code: str, page: int, total_pages: int, locked_user_id: int) -> InlineKeyboardMarkup:
    # 4 category buttons in 2 rows; the active one is marked
    buttons = [
        InlineKeyboardButton(
            text=("• " if code == active_code else "") + display,
            callback_data=f"allup:{code}:0:{locked_user_id}",
        )
        for code, display in list(RARITIES.items())[:4]
    ]
    rows = [buttons[:2], buttons[2:4]]
    rows = [row for row in rows if row]

    # page arrows only show up when a category is too long for one message
    if total_pages > 1:
        rows.append(
            [
                InlineKeyboardButton(text="◀️", callback_data=f"allup:{active_code}:{page - 1}:{locked_user_id}"),
                InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="allup_noop"),
                InlineKeyboardButton(text="▶️", callback_data=f"allup:{active_code}:{page + 1}:{locked_user_id}"),
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(Command("allup"))
async def cmd_allup(message: Message):
    if not is_admin(message.from_user.id):
        return

    if not RARITIES:
        await message.reply("No rarity categories configured.")
        return

    first_code = next(iter(RARITIES))
    text, page, total = await build_allup_page(first_code, 0)
    await message.answer(text, reply_markup=allup_keyboard(first_code, page, total, message.from_user.id))


@router.callback_query(F.data == "allup_noop")
async def allup_noop(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data.startswith("allup:"))
async def allup_switch(callback: CallbackQuery):
    _, code, page_raw, locked_user_id = callback.data.split(":", 3)

    if callback.from_user.id != int(locked_user_id) or not is_admin(callback.from_user.id):
        await callback.answer("🔒 Only the person who ran /allup can use this.", show_alert=True)
        return
    if code not in RARITIES:
        await callback.answer("Unknown category.", show_alert=True)
        return

    text, page, total = await build_allup_page(code, int(page_raw))
    try:
        await callback.message.edit_text(
            text, reply_markup=allup_keyboard(code, page, total, callback.from_user.id)
        )
    except Exception:
        pass  # same category tapped again — nothing changed
    await callback.answer()


# ---------- database backup (used here manually, and by main.py's scheduled loop) ----------

async def perform_backup(bot: Bot) -> int:
    """Upload the current DB file, pin it, then delete whatever backup was pinned before.
    Returns the new backup message's ID."""
    chat = await bot.get_chat(DB_BACKUP_GROUP_ID)
    previous_pinned = chat.pinned_message
    previous_message_id = previous_pinned.message_id if previous_pinned else None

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

    if previous_message_id:
        try:
            await bot.delete_message(chat_id=DB_BACKUP_GROUP_ID, message_id=previous_message_id)
        except Exception:
            pass  # old backup may already be gone

    return sent.message_id


@router.message(Command("backup"))
async def cmd_backup(message: Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return

    status = await message.reply("⏳ Backing up database...")
    try:
        await perform_backup(bot)
        await status.edit_text("✅ <b>Database backed up</b> — old backup removed, new one pinned.")
    except Exception as e:
        await status.edit_text(f"❌ Backup failed: <code>{e}</code>")


# ---------- /guess — guess the character, earn wons ----------

# Tweak any of these by adding the same name to config.py
GUESS_REWARD = getattr(_config, "GUESS_REWARD", 10)                                # wons for a win
GUESS_TIMEOUT_SECONDS = getattr(_config, "GUESS_TIMEOUT_SECONDS", 60)              # auto-end after
GUESS_REMINDER_SECONDS = getattr(_config, "GUESS_REMINDER_SECONDS", 30)            # "time left" reminder
GUESS_DAILY_WIN_LIMIT = getattr(_config, "GUESS_DAILY_WIN_LIMIT", 100)             # max rewarded wins per user/day
GUESS_FUZZY_THRESHOLD = getattr(_config, "GUESS_FUZZY_THRESHOLD", 0.70)            # similarity needed to count

ACTIVE_GUESSES: dict = {}          # chat_id -> game dict (one active game per chat)
_guess_chat_locks = defaultdict(asyncio.Lock)


def _normalize(text: str) -> str:
    text = re.sub(r"[^\w\s]", "", text.lower())
    return " ".join(text.split())


def _is_correct_guess(guess: str, name: str) -> bool:
    """Full name or any single word of it (3+ letters), allowing typos (>= 70% similar)."""
    g = _normalize(guess)
    if not g:
        return False
    n = _normalize(name)
    if g == n:
        return True

    candidates = [n] + [word for word in n.split() if len(word) >= 3]
    for candidate in candidates:
        if g == candidate:
            return True
        if difflib.SequenceMatcher(None, g, candidate).ratio() >= GUESS_FUZZY_THRESHOLD:
            return True
    return False


def guess_post_keyboard(url: Optional[str]) -> Optional[InlineKeyboardMarkup]:
    if not url:
        return None
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🎯 Go to Guess Post", url=url)]]
    )


async def _guess_timeout(bot: Bot, chat_id: int, game: dict):
    try:
        if GUESS_TIMEOUT_SECONDS > GUESS_REMINDER_SECONDS:
            await asyncio.sleep(GUESS_TIMEOUT_SECONDS - GUESS_REMINDER_SECONDS)
            if ACTIVE_GUESSES.get(chat_id) is not game:
                return
            try:
                await bot.send_message(
                    chat_id,
                    f"⏳ <b>{GUESS_REMINDER_SECONDS} seconds left!</b> Who is this character?",
                    reply_markup=guess_post_keyboard(game["url"]),
                )
            except Exception:
                pass
            await asyncio.sleep(GUESS_REMINDER_SECONDS)
        else:
            await asyncio.sleep(GUESS_TIMEOUT_SECONDS)
    except asyncio.CancelledError:
        return

    if ACTIVE_GUESSES.get(chat_id) is not game:
        return
    ACTIVE_GUESSES.pop(chat_id, None)

    name = html.escape(game["name"])
    try:
        await bot.edit_message_caption(
            chat_id=chat_id,
            message_id=game["message_id"],
            caption=f"<b>⏰ Time's up!</b>\n\nNobody guessed it. It was <b>{name}</b>.",
        )
    except Exception:
        pass
    try:
        await bot.send_message(
            chat_id,
            f"⏰ <b>Time's up!</b> The character was <b>{name}</b>.",
            reply_markup=guess_post_keyboard(game["url"]),
        )
    except Exception:
        pass


@router.message(Command("guess"))
async def cmd_guess(message: Message, bot: Bot):
    if message.from_user is None:
        return

    # group-only: /guess can't be played in the bot's DM (or channels)
    if message.chat.type not in ("group", "supergroup"):
        await message.reply("⚠️ <b>/guess</b> can only be played in groups, not in the bot's DM.")
        return

    chat_id = message.chat.id
    user_id = message.from_user.id

    # one start at a time per chat, so two quick /guess can't both slip through
    async with _guess_chat_locks[chat_id]:
        # 1) already an active game in this chat
        active = ACTIVE_GUESSES.get(chat_id)
        if active:
            await message.reply(
                "⚠️ A guess round is already running here.\n"
                "Finish it (or wait for it to end) before starting another.",
                reply_markup=guess_post_keyboard(active["url"]),
            )
            return

        # 2) must have started the bot (needed to receive wons)
        if not await db.get_user(user_id):
            await message.reply(
                "Please start the bot in DM first to play.",
                reply_markup=start_in_dm_keyboard(BOT_USERNAME),
            )
            return

        character = await db.get_random_character()
        if not character:
            await message.reply("No characters in the database yet.")
            return

        caption = (
            "<b>🎯 Guess the Character!</b>\n\n"
            "Send the character's name in this chat.\n\n"
            f"🏆 Reward: <b>{GUESS_REWARD} \u20a9</b>\n"
            f"⏱ Time: <b>{GUESS_TIMEOUT_SECONDS}s</b>"
        )
        sent = await message.answer_photo(photo=character["file_id"], caption=caption)

        try:
            url = sent.get_url()  # None in private chats
        except Exception:
            url = None

        game = {
            "name": character["name"],
            "message_id": sent.message_id,
            "url": url,
            "started_by": user_id,
            "notified": set(),
        }
        ACTIVE_GUESSES[chat_id] = game
        game["task"] = asyncio.create_task(_guess_timeout(bot, chat_id, game))


async def _has_active_guess(message: Message) -> bool:
    return message.chat.id in ACTIVE_GUESSES


@router.message(F.text, ~F.text.startswith("/"), _has_active_guess)
async def on_guess_message(message: Message, bot: Bot):
    chat_id = message.chat.id
    game = ACTIVE_GUESSES.get(chat_id)
    if not game or message.from_user is None:
        return

    if len(message.text) > 64 or not _is_correct_guess(message.text, game["name"]):
        return  # wrong guess: stay silent, no spam

    user_id = message.from_user.id

    # correct name, but check the player is allowed to earn
    if not await db.get_user(user_id):
        if user_id not in game["notified"]:
            game["notified"].add(user_id)
            await message.reply(
                "Right answer! But you need to start the bot in DM to earn wons.",
                reply_markup=start_in_dm_keyboard(BOT_USERNAME),
            )
        return

    wins_today = await db.get_guess_wins_today(user_id)
    if wins_today >= GUESS_DAILY_WIN_LIMIT:
        if user_id not in game["notified"]:
            game["notified"].add(user_id)
            await message.reply(
                f"🚫 You've reached today's limit of <b>{GUESS_DAILY_WIN_LIMIT}</b> guess wins. "
                "Come back tomorrow — let someone else take this one!"
            )
        return

    # claim the round atomically (no await between check and pop)
    if ACTIVE_GUESSES.get(chat_id) is not game:
        return
    ACTIVE_GUESSES.pop(chat_id, None)
    game["task"].cancel()

    await db.add_won(user_id, GUESS_REWARD)
    await db.add_guess_win(user_id)

    name = html.escape(game["name"])
    mention = f'<a href="tg://user?id={user_id}">{html.escape(message.from_user.full_name)}</a>'

    try:
        await bot.edit_message_caption(
            chat_id=chat_id,
            message_id=game["message_id"],
            caption=f"<b>✅ Guessed!</b>\n\nIt was <b>{name}</b>.",
        )
    except Exception:
        pass

    await message.reply(
        f"🎉 {mention} guessed it right!\n\n"
        f"Character: <b>{name}</b>\n"
        f"Reward: <b>+{GUESS_REWARD} \u20a9</b>\n"
        f"<i>Daily wins: {wins_today + 1}/{GUESS_DAILY_WIN_LIMIT}</i>",
        reply_markup=guess_post_keyboard(game["url"]),
    )


# ---------- /dbattle — Lookism Roster War (Versus-style draft) ----------
#
# Flow: challenge -> accept/reject -> draft -> ready check -> clash.
# The whole battle lives in ONE message. It starts as the challenge image
# (/upload dbattle) and is only ever edited: accept/reject, every pull (the
# image becomes the pulled character), assign/skip, ready check and the final
# result all edit that same message.
# Draft: players alternate turns. On your turn you pull a random character,
# then assign it to one of your 7 open slots (Power, Speed, Defense,
# Skill, Sense, Will, Aura) or skip it (max 2 skips each).
# Clash: each slot compares that one stat between the two characters sitting
# in it. Higher stat wins the slot (+1), a tie splits it (+0.5 each).
# Highest total wins; a tied score is broken by total stat points.

BATTLE_CHALLENGE_SECONDS = getattr(_config, "BATTLE_CHALLENGE_SECONDS", 60)   # accept/reject window
BATTLE_TURN_SECONDS = getattr(_config, "BATTLE_TURN_SECONDS", 90)             # time per draft/ready step
BATTLE_MAX_SKIPS = 2

STAT_NAMES = ["Power", "Speed", "Defense", "Skill", "Sense", "Will", "Aura"]
SLOT_COUNT = len(STAT_NAMES)

# Image key managed with /upload (see VALID_UPLOAD_KEYS)
BATTLE_IMAGE_KEY = "dbattle"

ACTIVE_BATTLES: dict = {}     # chat_id -> battle dict (one per chat)
_battle_users: set = set()    # user ids currently in a battle (pending or running)


def _mention(user_id: int, name: str) -> str:
    return f'<a href="tg://user?id={user_id}">{html.escape(name)}</a>'


def get_battle_stats(character) -> list:
    """Seven values 1-10: from char_info.py, else a fixed rarity-based roll."""
    listed = char_info.get_char_stats(character["char_id"])  # stats from char_info.py
    if listed:
        return [max(1, min(10, v)) for v in listed]

    codes = list(RARITIES.keys())  # assumed ordered lowest -> highest rarity
    rank = codes.index(character["rarity"]) if character["rarity"] in codes else 0
    tier = rank / (len(codes) - 1) if len(codes) > 1 else 0.5
    base = 2.0 + 5.0 * tier   # 2 (lowest rarity) .. 7 (highest)
    rng = random.Random(character["char_id"])  # same character = same stats every time
    return [max(1, min(10, round(base + rng.uniform(-2, 2)))) for _ in range(7)]


def _side_of(battle: dict, user_id: int) -> Optional[int]:
    if user_id == battle["p1"]["id"]:
        return 1
    if user_id == battle["p2"]["id"]:
        return 2
    return None


def _player(battle: dict, side: int) -> dict:
    return battle["p1"] if side == 1 else battle["p2"]


def _used_char_ids(battle: dict) -> set:
    used = {c["char_id"] for roster in battle["rosters"].values() for c in roster.values()}
    if battle["pending"]:
        used.add(battle["pending"]["char_id"])
    return used


def _short(name: str, limit: int = 16) -> str:
    return html.escape(name if len(name) <= limit else name[: limit - 1] + "…")


def _roster_block(battle: dict, side: int) -> str:
    roster = battle["rosters"][side]
    lines = []
    for i, stat in enumerate(STAT_NAMES):
        card = roster.get(i)
        if card:
            lines.append(f"{stat} ➜ {_short(card['name'])}")
        else:
            lines.append(f"{stat} ➜ —")
    return "\n".join(lines)


def _bold(text: str) -> str:
    """Wraps a whole caption in bold (inner <b> tags removed so they don't nest)."""
    return "<b>" + text.replace("<b>", "").replace("</b>", "") + "</b>"


def challenge_text(battle: dict, footer: Optional[str] = None) -> str:
    p1, p2 = battle["p1"], battle["p2"]
    if footer is None:
        footer = f"{_mention(p2['id'], p2['name'])} what you wanna do ?"
    return _bold(
        f"{_mention(p1['id'], p1['name'])} challenged you in a draft Battle !\n\n"
        f"{footer}"
    )


def render_battle_card(battle: dict, footer: Optional[str] = None) -> str:
    p1, p2 = battle["p1"], battle["p2"]
    pulled = battle["pending"] if battle["state"] == "drafting" else None

    if footer is None:
        if battle["state"] == "drafting":
            current = _player(battle, battle["turn"])
            action = "assign the card" if battle["pending"] else "pull a card"
            footer = f"Turn : {_mention(current['id'], current['name'])} — {action}"
        elif battle["state"] == "ready":
            waiting = [
                _mention(_player(battle, s)["id"], _player(battle, s)["name"])
                for s in (1, 2) if not battle["ready"][s]
            ]
            footer = "Ready check — waiting for " + " & ".join(waiting)
        else:
            footer = "—"

    offers = [
        html.escape(_player(battle, s)["name"]) for s in (1, 2) if battle["draw"][s]
    ]
    if offers and battle["state"] == "drafting":
        footer += f"\nDraw offered by {', '.join(offers)}"

    pulled_block = ""
    if pulled:
        current = _player(battle, battle["turn"])
        pulled_block = (
            f"{_mention(current['id'], current['name'])} pulled <b>{html.escape(pulled['name'])}</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━\n\n"
        )

    return _bold(
        "<b>LOOKISM ROSTER WAR</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n\n"
        f"User 1 : {_mention(p1['id'], p1['name'])}  ({len(battle['rosters'][1])}/{SLOT_COUNT})\n\n"
        f"{_roster_block(battle, 1)}\n\n"
        f"User 2 : {_mention(p2['id'], p2['name'])}  ({len(battle['rosters'][2])}/{SLOT_COUNT})\n\n"
        f"{_roster_block(battle, 2)}\n\n"
        "━━━━━━━━━━━━━━━━━━━\n\n"
        f"{pulled_block}"
        f"{footer}"
    )


# ---------- keyboards ----------

def battle_challenge_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="Accept", callback_data="dbattle:accept"),
            InlineKeyboardButton(text="Reject", callback_data="dbattle:reject"),
        ]]
    )


def battle_board_keyboard(battle: dict) -> Optional[InlineKeyboardMarkup]:
    if battle["state"] == "drafting":
        if battle["pending"]:
            return battle_card_keyboard(battle, battle["turn"])  # slot buttons under the pulled card
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Pull Character", callback_data="dbattle:pull")],
            [InlineKeyboardButton(text="Let's Draw", callback_data="dbattle:draw")],
        ])
    if battle["state"] == "ready":
        return InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Ready", callback_data="dbattle:ready")]]
        )
    return None


def battle_card_keyboard(battle: dict, side: int) -> InlineKeyboardMarkup:
    """Slot buttons for the pulled card — only the slots this player hasn't filled yet."""
    roster = battle["rosters"][side]
    buttons = [
        InlineKeyboardButton(text=STAT_NAMES[i], callback_data=f"dbattle:slot:{i}")
        for i in range(SLOT_COUNT) if i not in roster
    ]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    skips = battle["skips"][side]
    if skips > 0:
        rows.append([InlineKeyboardButton(text=f"Skip Card ({skips} left)", callback_data="dbattle:skip")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ---------- helpers ----------

def _board_image(battle: dict) -> Optional[str]:
    """Image the battle message should show: the pulled character while a card is pending,
    otherwise the /upload dbattle image."""
    if battle["pending"] and battle["state"] == "drafting":
        return battle["pending"]["file_id"]
    return battle.get("base_image")


async def _refresh_board(
    bot: Bot,
    battle: dict,
    footer: Optional[str] = None,
    keyboard=True,
    text: Optional[str] = None,
) -> bool:
    """Edits the single battle message (never sends a new one). Returns False if the edit failed."""
    has_photo = bool(battle.get("base_image"))
    if text is None:
        text = render_battle_card(battle, footer=footer)
    markup = battle_board_keyboard(battle) if keyboard else None

    try:
        if has_photo:
            image = _board_image(battle)
            if image != battle.get("shown_image"):
                await bot.edit_message_media(
                    chat_id=battle["chat_id"],
                    message_id=battle["message_id"],
                    media=InputMediaPhoto(media=image, caption=text, show_caption_above_media=True),
                    reply_markup=markup,
                )
                battle["shown_image"] = image
            else:
                await bot.edit_message_caption(
                    chat_id=battle["chat_id"],
                    message_id=battle["message_id"],
                    caption=text,
                    show_caption_above_media=True,
                    reply_markup=markup,
                )
        else:
            await bot.edit_message_text(
                chat_id=battle["chat_id"],
                message_id=battle["message_id"],
                text=text,
                reply_markup=markup,
            )
        return True
    except TelegramBadRequest as e:
        return "not modified" in str(e).lower()  # unchanged counts as fine
    except Exception:
        return False  # message deleted etc.


def _end_battle(chat_id: int, battle: dict):
    battle["state"] = "done"
    if ACTIVE_BATTLES.get(chat_id) is battle:
        ACTIVE_BATTLES.pop(chat_id, None)
    _battle_users.discard(battle["p1"]["id"])
    _battle_users.discard(battle["p2"]["id"])
    task = battle.get("task")
    if task and task is not asyncio.current_task():
        task.cancel()


def _arm_battle_timer(bot: Bot, chat_id: int, battle: dict, seconds: int):
    task = battle.get("task")
    if task and task is not asyncio.current_task():
        task.cancel()
    battle["task"] = asyncio.create_task(_battle_timeout(bot, chat_id, battle, seconds))


async def _battle_timeout(bot: Bot, chat_id: int, battle: dict, seconds: int):
    try:
        await asyncio.sleep(seconds)
    except asyncio.CancelledError:
        return
    if ACTIVE_BATTLES.get(chat_id) is not battle:
        return

    text = None
    footer = None
    if battle["state"] == "pending":
        text = challenge_text(battle, footer="Challenge expired — no answer.")
    elif battle["state"] == "ready":
        idle = [html.escape(_player(battle, s)["name"]) for s in (1, 2) if not battle["ready"][s]]
        footer = f"Battle cancelled — {' & '.join(idle)} didn't ready up in time."
    else:
        idle = _player(battle, battle["turn"])
        footer = f"Battle cancelled — {html.escape(idle['name'])} didn't play in time."

    _end_battle(chat_id, battle)
    await _refresh_board(bot, battle, footer=footer, keyboard=False, text=text)


def resolve_battle(battle: dict):
    """Slot-by-slot clash: each slot compares its own stat. Win = +1, tie = +0.5 each.
    A tied total is broken by total stat points across the roster.
    Returns (stat_entries, summary) as plain text - the caller builds one bold message from them."""
    p1, p2 = battle["p1"], battle["p2"]
    r1, r2 = battle["rosters"][1], battle["rosters"][2]

    score1 = score2 = 0.0
    total1 = total2 = 0
    stat_messages = []
    for i, stat in enumerate(STAT_NAMES):
        c1, c2 = r1[i], r2[i]
        v1, v2 = get_battle_stats(c1)[i], get_battle_stats(c2)[i]
        total1 += v1
        total2 += v2
        n1, n2 = html.escape(c1["name"]), html.escape(c2["name"])
        if v1 > v2:
            score1 += 1
            line = f"{n1} defeated {n2} in {stat}"
            point = f"Point : {_mention(p1['id'], p1['name'])}"
        elif v2 > v1:
            score2 += 1
            line = f"{n2} defeated {n1} in {stat}"
            point = f"Point : {_mention(p2['id'], p2['name'])}"
        else:
            score1 += 0.5
            score2 += 0.5
            line = f"{n1} and {n2} tied in {stat}"
            point = "Point : split (0.5 each)"
        stat_messages.append(f"{line}\n{point}")

    def fmt(x: float) -> str:
        return str(int(x)) if x == int(x) else str(x)

    lines = [f"<b>Score :</b> {fmt(score1)} – {fmt(score2)}"]

    if score1 != score2:
        champion = p1 if score1 > score2 else p2
        verdict = f"Winner : {_mention(champion['id'], champion['name'])}"
    elif total1 != total2:
        champion = p1 if total1 > total2 else p2
        lines.append("Tied on score — the stronger overall roster takes it.")
        verdict = f"Winner : {_mention(champion['id'], champion['name'])}"
    else:
        verdict = "It's a draw — both rosters are perfectly matched."

    summary = (
        "BATTLE RESULT\n━━━━━━━━━━━━━━━━━━━\n"
        + "\n".join(lines) + "\n" + verdict
    )
    return stat_messages, summary


# ---------- /guide ----------

GUIDE_TITLE = "<b>📖 LOOKISM ROSTER WAR — GUIDE</b>\n━━━━━━━━━━━━━━━━━━━\n\n"

GUIDE_MENU_TEXT = (
    GUIDE_TITLE
    + "A 1v1 draft battle started with /dbattle. Pull characters, place them in the right "
    "slots, then let the two rosters clash.\n\n"
    "<b>Tap a button below to read a section.</b>"
)

GUIDE_SECTIONS = {
    "stats": (
        "Stats",
        "<b>📊 THE 7 STATS</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        "Every character has 7 stats. Each one is a slot in your roster:\n\n"
        "• <b>Power</b> — raw strength and hitting force\n\n"
        "• <b>Speed</b> — movement, reflexes and attack speed\n\n"
        "• <b>Defense</b> — how much punishment they can take\n\n"
        "• <b>Skill</b> — fighting technique, style and experience\n\n"
        "• <b>Sense</b> — battle instinct and reacting in the moment\n\n"
        "• <b>Will</b> — determination and pushing past limits\n\n"
        "• <b>Aura</b> — presence, charisma and intimidation\n\n"
        "Every character is stronger in some stats and weaker in others. "
        "Choose the slot where your pulled character fits best."
    ),
    "play": (
        "How to Play",
        "<b>⚔️ HOW TO PLAY</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        "<b>1. Challenge</b>\n"
        f"Use /dbattle to challenge someone. They have {BATTLE_CHALLENGE_SECONDS} seconds to "
        "Accept. Either player can Reject.\n\n"
        "<b>2. Draft</b>\n"
        "Players take turns. On your turn:\n"
        "• Tap <b>Pull Character</b> to get a random character\n"
        "• Tap a stat slot to place them there\n"
        f"• Or tap <b>Skip Card</b> to throw the card away (max {BATTLE_MAX_SKIPS} skips each)\n\n"
        f"You have {BATTLE_TURN_SECONDS} seconds per step, or the battle is cancelled. "
        "A character appears only once per battle, and a filled slot is locked.\n\n"
        "<b>3. Ready</b>\n"
        "When both rosters have all 7 slots filled, both players tap <b>Ready</b>.\n\n"
        "<b>Let's Draw</b> — if both players tap it during the draft, the battle ends in a draw."
    ),
    "clash": (
        "Clash & Scoring",
        "<b>🏆 CLASH & SCORING</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        "When both players are ready, each slot is decided on its own. Only that slot's stat "
        "is compared between the two characters sitting in it:\n\n"
        "• The stronger one wins the slot → <b>+1 point</b>\n"
        "• An even matchup → <b>+0.5 point each</b>\n\n"
        "Every slot is announced in its own message, and then the final result is shown.\n\n"
        "The player with the higher score wins. If the score is tied, the stronger overall "
        "roster wins. If even that is equal, it's a draw."
    ),
    "example": (
        "Example",
        "<b>📌 EXAMPLE</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        "You pull <b>Tom Lee</b> and place him in <b>Power</b>.\n\n"
        "Next you pull a card you don't like, so you skip it and pull again. "
        "You get a technical fighter and place him in <b>Skill</b>.\n\n"
        "Your opponent does the same. After 14 pulls both rosters are full and both players "
        "tap Ready. Then the clash begins:\n\n"
        "<b>Tom Lee defeated Jason in Power</b>\n\n"
        "<b>Zoe Park defeated Logan Lee in Speed</b>\n\n"
        "<b>Vasco defeated Kouji in Defense</b>\n\n"
        "<b>Kitae Kim and Goo Kim tied in Skill</b>\n\n"
        "…and so on for the other 3 slots.\n\n"
        "Each win gives a point to that player. If the final score is <b>4 – 3</b>, you win."
    ),
    "tips": (
        "Tips",
        "<b>💡 TIPS</b>\n━━━━━━━━━━━━━━━━━━━\n\n"
        "• Put your best characters in the slot where they shine\n\n"
        "• Don't waste a great card on a slot where they're average\n\n"
        "• Save your skips for when you really need them\n\n"
        "• Fill the hardest slots early while your options are open\n\n"
        "• Watch your opponent's roster and plan around their gaps"
    ),
}


def guide_menu_keyboard(user_id: int) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=label, callback_data=f"guide:{key}:{user_id}")
        for key, (label, _) in GUIDE_SECTIONS.items()
    ]
    # Two per row; the odd last button takes the full row so nothing looks off-centre
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def guide_section_keyboard(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Back", callback_data=f"guide:menu:{user_id}")]]
    )


@router.message(Command("guide"))
async def cmd_guide(message: Message):
    if message.from_user is None:
        return
    await message.answer(GUIDE_MENU_TEXT, reply_markup=guide_menu_keyboard(message.from_user.id))


@router.callback_query(F.data.startswith("guide:"))
async def guide_navigate(callback: CallbackQuery):
    try:
        _, key, owner = callback.data.split(":")
        owner_id = int(owner)
    except ValueError:
        await callback.answer()
        return

    if callback.from_user.id != owner_id:
        await callback.answer("Send /guide to open your own guide.", show_alert=True)
        return

    if key == "menu":
        text, markup = GUIDE_MENU_TEXT, guide_menu_keyboard(owner_id)
    elif key in GUIDE_SECTIONS:
        text, markup = GUIDE_SECTIONS[key][1], guide_section_keyboard(owner_id)
    else:
        await callback.answer()
        return

    try:
        await callback.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        pass  # same section tapped again
    await callback.answer()


# ---------- /dbattle ----------

@router.message(Command("dbattle"))
async def cmd_dbattle(message: Message, bot: Bot):
    if message.from_user is None:
        return
    if message.chat.type == "private":
        await message.reply("Use /dbattle in a group, replying to the person you want to challenge.")
        return

    target = message.reply_to_message.from_user if message.reply_to_message else None
    if target is None or target.is_bot:
        await message.reply("Reply to a player's message with /dbattle to challenge them.")
        return
    if target.id == message.from_user.id:
        await message.reply("You can't challenge yourself.")
        return

    chat_id = message.chat.id
    if chat_id in ACTIVE_BATTLES:
        await message.reply("A battle is already running in this chat. Wait for it to finish.")
        return
    if message.from_user.id in _battle_users or target.id in _battle_users:
        await message.reply("One of you is already in a battle.")
        return

    battle = {
        "state": "pending",                 # pending -> drafting -> ready -> done
        "chat_id": chat_id,
        "p1": {"id": message.from_user.id, "name": message.from_user.full_name},
        "p2": {"id": target.id, "name": target.full_name},
        "turn": 1,
        "rosters": {1: {}, 2: {}},          # slot index -> character row
        "pending": None,                    # pulled character waiting for a slot
        "base_image": None,                 # /upload dbattle image (None = text-only battle)
        "shown_image": None,                # file_id the battle message currently displays
        "skips": {1: BATTLE_MAX_SKIPS, 2: BATTLE_MAX_SKIPS},
        "ready": {1: False, 2: False},
        "draw": {1: False, 2: False},
        "message_id": None,
        "busy": False,
        "task": None,
    }
    # register right away (no await before this) so two /dbattle can't both start
    ACTIVE_BATTLES[chat_id] = battle
    _battle_users.update({battle["p1"]["id"], battle["p2"]["id"]})

    try:
        # Set with: /upload dbattle  (reply to a photo). Without it the battle is text-only.
        image = await db.get_image(BATTLE_IMAGE_KEY)
        text = challenge_text(battle)
        if image:
            sent = await message.answer_photo(
                photo=image, caption=text, reply_markup=battle_challenge_keyboard(),
                show_caption_above_media=True,
            )
            battle["base_image"] = image
            battle["shown_image"] = image
        else:
            sent = await message.answer(text, reply_markup=battle_challenge_keyboard())
    except Exception:
        _end_battle(chat_id, battle)
        raise

    battle["message_id"] = sent.message_id
    _arm_battle_timer(bot, chat_id, battle, BATTLE_CHALLENGE_SECONDS)


def _get_battle_for(callback: CallbackQuery):
    """The battle whose (single) message this button belongs to."""
    battle = ACTIVE_BATTLES.get(callback.message.chat.id)
    if battle and callback.message.message_id == battle["message_id"]:
        return battle
    return None


async def _stale(callback: CallbackQuery):
    await callback.answer("This button is no longer active.", show_alert=True)


# ---------- accept / reject ----------

@router.callback_query(F.data == "dbattle:accept")
async def dbattle_accept(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "pending":
        await callback.answer("This challenge is no longer active.", show_alert=True)
        return
    if callback.from_user.id != battle["p2"]["id"]:
        await callback.answer("Only the challenged player can answer.", show_alert=True)
        return

    chat_id = callback.message.chat.id
    battle["state"] = "drafting"
    battle["turn"] = random.choice([1, 2])
    _arm_battle_timer(bot, chat_id, battle, BATTLE_TURN_SECONDS)
    await _refresh_board(bot, battle)  # same message, same image
    await callback.answer("Challenge accepted!")


@router.callback_query(F.data == "dbattle:reject")
async def dbattle_reject(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "pending":
        await callback.answer("This challenge is no longer active.", show_alert=True)
        return
    # Both the challenger and the challenged player can reject
    rejecter = callback.from_user.id
    if rejecter not in (battle["p1"]["id"], battle["p2"]["id"]):
        await callback.answer("Only the players in this challenge can reject.", show_alert=True)
        return
    who = battle["p1"] if rejecter == battle["p1"]["id"] else battle["p2"]

    chat_id = callback.message.chat.id
    _end_battle(chat_id, battle)
    await _refresh_board(
        bot, battle, keyboard=False,
        text=challenge_text(battle, footer=f"{_mention(who['id'], who['name'])} rejected the challenge."),
    )
    await callback.answer()


# ---------- draft: pull / assign / skip ----------

@router.callback_query(F.data == "dbattle:pull")
async def dbattle_pull(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "drafting":
        await _stale(callback)
        return

    side = battle["turn"]
    player = _player(battle, side)
    if callback.from_user.id != player["id"]:
        await callback.answer("It's not your turn!", show_alert=True)
        return
    if battle["pending"]:
        await callback.answer("Assign or skip your pulled card first.", show_alert=True)
        return
    if battle["busy"]:
        await callback.answer()
        return

    chat_id = callback.message.chat.id
    battle["busy"] = True
    try:
        used = _used_char_ids(battle)
        character = None
        for _ in range(10):  # never the same character twice in one battle
            candidate = await db.get_random_character()
            if not candidate:
                await callback.answer("No characters in the database yet.", show_alert=True)
                return
            if candidate["char_id"] not in used:
                character = candidate
                break
        if not character:
            await callback.answer("Couldn't find a fresh character — try again.", show_alert=True)
            return

        if ACTIVE_BATTLES.get(chat_id) is not battle or battle["state"] != "drafting":
            await callback.answer()  # ended while we were fetching
            return

        # The battle message itself turns into the pulled character (image + caption + slot buttons)
        battle["pending"] = character
        if not await _refresh_board(bot, battle):
            battle["pending"] = None  # couldn't show the card, so don't strand the turn
            await callback.answer("Couldn't show the card — pull again.", show_alert=True)
            return

        _arm_battle_timer(bot, chat_id, battle, BATTLE_TURN_SECONDS)
        await callback.answer()
    finally:
        battle["busy"] = False


@router.callback_query(F.data.startswith("dbattle:slot:"))
async def dbattle_slot(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "drafting" or not battle["pending"]:
        await _stale(callback)
        return

    side = battle["turn"]
    if callback.from_user.id != _player(battle, side)["id"]:
        await callback.answer("It's not your turn!", show_alert=True)
        return

    try:
        slot = int(callback.data.split(":")[2])
    except (ValueError, IndexError):
        await callback.answer()
        return
    if not 0 <= slot < SLOT_COUNT:
        await callback.answer()
        return
    if slot in battle["rosters"][side]:
        await callback.answer("That slot is already filled.", show_alert=True)
        return

    chat_id = callback.message.chat.id
    character = battle["pending"]
    battle["rosters"][side][slot] = character
    battle["pending"] = None
    await callback.answer(f"{STAT_NAMES[slot]} assigned!")

    if len(battle["rosters"][1]) == SLOT_COUNT and len(battle["rosters"][2]) == SLOT_COUNT:
        battle["state"] = "ready"
        battle["draw"] = {1: False, 2: False}
    else:
        battle["turn"] = 2 if side == 1 else 1

    _arm_battle_timer(bot, chat_id, battle, BATTLE_TURN_SECONDS)
    await _refresh_board(bot, battle)


@router.callback_query(F.data == "dbattle:skip")
async def dbattle_skip(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "drafting" or not battle["pending"]:
        await _stale(callback)
        return

    side = battle["turn"]
    if callback.from_user.id != _player(battle, side)["id"]:
        await callback.answer("It's not your turn!", show_alert=True)
        return
    if battle["skips"][side] <= 0:
        await callback.answer("You have no skips left.", show_alert=True)
        return

    battle["skips"][side] -= 1
    battle["pending"] = None
    left = battle["skips"][side]
    await callback.answer(f"Skipped — {left} left.")
    _arm_battle_timer(bot, callback.message.chat.id, battle, BATTLE_TURN_SECONDS)
    await _refresh_board(bot, battle)  # same player pulls again


# ---------- draw offer / ready / clash ----------

@router.callback_query(F.data == "dbattle:draw")
async def dbattle_draw(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "drafting":
        await _stale(callback)
        return

    side = _side_of(battle, callback.from_user.id)
    if side is None:
        await callback.answer("You're not in this battle.", show_alert=True)
        return
    if battle["draw"][side]:
        await callback.answer("You already offered a draw.", show_alert=True)
        return

    battle["draw"][side] = True
    chat_id = callback.message.chat.id

    if battle["draw"][1] and battle["draw"][2]:
        _end_battle(chat_id, battle)
        await _refresh_board(bot, battle, footer="Both players agreed — the battle ended in a draw.", keyboard=False)
        await callback.answer("Draw agreed.")
        return

    await callback.answer("Draw offer sent!")
    await _refresh_board(bot, battle)


@router.callback_query(F.data == "dbattle:ready")
async def dbattle_ready(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "ready":
        await _stale(callback)
        return

    side = _side_of(battle, callback.from_user.id)
    if side is None:
        await callback.answer("You're not in this battle.", show_alert=True)
        return
    if battle["ready"][side]:
        await callback.answer("You're already ready.", show_alert=True)
        return

    battle["ready"][side] = True
    chat_id = callback.message.chat.id

    if not (battle["ready"][1] and battle["ready"][2]):
        _arm_battle_timer(bot, chat_id, battle, BATTLE_TURN_SECONDS)
        await callback.answer("You're ready!")
        await _refresh_board(bot, battle)
        return

    _end_battle(chat_id, battle)
    await callback.answer("Clash!")

    stat_messages, summary = resolve_battle(battle)

    # Everything happens on the ONE battle message: each stat result is added to it,
    # then the final result. A new message is only sent if the battle message can't be edited.
    header = _bold("<b>LOOKISM ROSTER WAR</b>\n━━━━━━━━━━━━━━━━━━━\n\nBoth rosters are ready — the clash begins!")
    board_ok = await _refresh_board(bot, battle, keyboard=False, text=header)
    if not board_ok:
        await bot.send_message(chat_id, header)

    async def _show(text: str):
        nonlocal board_ok
        if board_ok:
            board_ok = await _refresh_board(bot, battle, keyboard=False, text=text)
        if not board_ok:
            await bot.send_message(chat_id, text)

    shown = []
    for entry in stat_messages:
        await asyncio.sleep(1.5)
        shown.append(entry)
        await _show(_bold("\n\n".join(shown)))

    await asyncio.sleep(1.5)
    await _show(_bold("\n\n".join(shown + [summary])))
