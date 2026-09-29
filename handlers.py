import asyncio
import difflib
import html
import random
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Router, F, Bot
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
}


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
            "Available queries:\n"
            "• <b>start</b> — start image\n"
            "• <b>choose</b> — character choose image"
        )
        return

    query = parts[1].strip().lower()
    if query not in VALID_UPLOAD_KEYS:
        await message.reply(
            "Unknown query. Available queries:\n"
            "• <b>start</b> — start image\n"
            "• <b>choose</b> — character choose image"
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


# ---------- /dbattle — Lookism Roster War ----------

BATTLE_CHALLENGE_SECONDS = getattr(_config, "BATTLE_CHALLENGE_SECONDS", 60)   # accept/reject window
BATTLE_TURN_SECONDS = getattr(_config, "BATTLE_TURN_SECONDS", 45)             # time to pull on your turn

STAT_NAMES = ["Power", "Speed", "Durability", "Technique", "Instinct", "Willpower", "Presence"]

ACTIVE_BATTLES: dict = {}     # chat_id -> battle dict (one per chat)
_battle_users: set = set()    # user ids currently in a battle (pending or running)


def _mention(user_id: int, name: str) -> str:
    return f'<a href="tg://user?id={user_id}">{html.escape(name)}</a>'


def get_battle_stats(character) -> list:
    """Seven values 0-3: /setstats override, else char_info.py, else a fixed rarity-based roll."""
    raw = character["stats"] if "stats" in character.keys() else None
    if raw:
        try:
            values = [int(x) for x in raw.split(",")]
            if len(values) == 7:
                return [max(0, min(3, v)) for v in values]
        except ValueError:
            pass

    listed = char_info.get_char_stats(character["char_id"])  # stats from char_info.py
    if listed:
        return [max(0, min(3, v)) for v in listed]

    codes = list(RARITIES.keys())  # assumed ordered lowest -> highest rarity
    rank = codes.index(character["rarity"]) if character["rarity"] in codes else 0
    tier = rank / (len(codes) - 1) if len(codes) > 1 else 0.5
    base = 0.6 + 1.8 * tier
    rng = random.Random(character["char_id"])  # same character = same stats every time
    return [max(1, min(3, round(base + rng.uniform(-0.9, 0.9)))) for _ in range(7)]


def _bar(value: Optional[int]) -> str:
    value = value or 0
    return "●" * value + "○" * (3 - value)


def _stat_block(stats: Optional[list]) -> str:
    stats = stats or [None] * 7
    return "\n".join(f"⦿  {n:<14} ➜  {_bar(v)}" for n, v in zip(STAT_NAMES, stats))


def render_battle_card(battle: dict, footer: Optional[str] = None) -> str:
    p1, p2 = battle["p1"], battle["p2"]
    pulls = battle["pulls"]

    def stats_of(i):
        return get_battle_stats(pulls[i]) if pulls[i] else None

    if pulls[1] and pulls[2]:
        pulled = f"{html.escape(pulls[1]['name'])} vs {html.escape(pulls[2]['name'])}"
    elif pulls[1]:
        pulled = f"{html.escape(pulls[1]['name'])} vs ?"
    else:
        pulled = "—"

    current = battle["p1"] if battle["turn"] == 1 else battle["p2"]
    turn_line = footer or f"Turn : {_mention(current['id'], current['name'])}"

    return (
        "<b>LOOKISM ROSTER WAR</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"User 1 : {_mention(p1['id'], p1['name'])}\n{_stat_block(stats_of(1))}\n\n"
        f"User 2 : {_mention(p2['id'], p2['name'])}\n{_stat_block(stats_of(2))}\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"{turn_line}\n"
        f"Pulled : {pulled}"
    )


def battle_challenge_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="✅ Accept", callback_data="dbattle:accept"),
            InlineKeyboardButton(text="❌ Reject", callback_data="dbattle:reject"),
        ]]
    )


def battle_pull_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🎴 Pull Character", callback_data="dbattle:pull")]]
    )


def _end_battle(chat_id: int, battle: dict):
    if ACTIVE_BATTLES.get(chat_id) is battle:
        ACTIVE_BATTLES.pop(chat_id, None)
    _battle_users.discard(battle["p1"]["id"])
    _battle_users.discard(battle["p2"]["id"])
    task = battle.get("task")
    if task and task is not asyncio.current_task():
        task.cancel()


def _arm_battle_timer(bot: Bot, chat_id: int, battle: dict, seconds: int):
    task = battle.get("task")
    if task:
        task.cancel()
    battle["task"] = asyncio.create_task(_battle_timeout(bot, chat_id, battle, seconds))


async def _battle_timeout(bot: Bot, chat_id: int, battle: dict, seconds: int):
    try:
        await asyncio.sleep(seconds)
    except asyncio.CancelledError:
        return
    if ACTIVE_BATTLES.get(chat_id) is not battle:
        return

    if battle["state"] == "pending":
        footer = "⌛ Challenge expired — no answer."
    else:
        idle = battle["p1"] if battle["turn"] == 1 else battle["p2"]
        footer = f"⏰ Battle cancelled — {html.escape(idle['name'])} didn't pull in time."

    _end_battle(chat_id, battle)
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=battle["message_id"],
            text=render_battle_card(battle, footer=footer),
            reply_markup=None,
        )
    except Exception:
        pass


def resolve_battle(battle: dict):
    """Damage (Power+Technique), Tempo (Speed+Instinct), Endurance (Durability+Willpower);
    most categories wins, Presence breaks a tie."""
    a = get_battle_stats(battle["pulls"][1])
    b = get_battle_stats(battle["pulls"][2])
    p1, p2 = battle["p1"], battle["p2"]

    categories = [
        ("⚔️ Damage", "Power + Technique", a[0] + a[3], b[0] + b[3]),
        ("💨 Tempo", "Speed + Instinct", a[1] + a[4], b[1] + b[4]),
        ("🛡 Endurance", "Durability + Willpower", a[2] + a[5], b[2] + b[5]),
    ]

    points1 = points2 = 0
    lines = []
    for label, formula, x, y in categories:
        if x > y:
            points1 += 1
            winner = html.escape(p1["name"])
        elif y > x:
            points2 += 1
            winner = html.escape(p2["name"])
        else:
            winner = "Draw"
        lines.append(f"{label} ({formula}): <b>{x}</b> vs <b>{y}</b> ➜ {winner}")

    if points1 != points2:
        champion = p1 if points1 > points2 else p2
        verdict = f"🏆 Winner : {_mention(champion['id'], champion['name'])}"
    elif a[6] != b[6]:
        champion = p1 if a[6] > b[6] else p2
        lines.append(f"👑 Presence tiebreak: <b>{a[6]}</b> vs <b>{b[6]}</b>")
        verdict = f"🏆 Winner : {_mention(champion['id'], champion['name'])}"
    else:
        verdict = "🤝 It's a draw — both fighters are still standing."

    return "<b>⚔️ BATTLE RESULT</b>\n━━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n\n" + verdict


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
        await message.reply("⚠️ A battle is already running in this chat. Wait for it to finish.")
        return
    if message.from_user.id in _battle_users or target.id in _battle_users:
        await message.reply("⚠️ One of you is already in a battle.")
        return

    battle = {
        "state": "pending",
        "p1": {"id": message.from_user.id, "name": message.from_user.full_name},
        "p2": {"id": target.id, "name": target.full_name},
        "turn": 1,
        "pulls": {1: None, 2: None},
        "message_id": None,
        "busy": False,
        "task": None,
    }
    # register right away (no await before this) so two /dbattle can't both start
    ACTIVE_BATTLES[chat_id] = battle
    _battle_users.update({battle["p1"]["id"], battle["p2"]["id"]})

    try:
        sent = await message.answer(
            render_battle_card(
                battle,
                footer=f"{_mention(battle['p2']['id'], battle['p2']['name'])}, "
                       f"{_mention(battle['p1']['id'], battle['p1']['name'])} challenged you!",
            ),
            reply_markup=battle_challenge_keyboard(),
        )
    except Exception:
        _end_battle(chat_id, battle)
        raise

    battle["message_id"] = sent.message_id
    _arm_battle_timer(bot, chat_id, battle, BATTLE_CHALLENGE_SECONDS)


def _get_battle_for(callback: CallbackQuery):
    battle = ACTIVE_BATTLES.get(callback.message.chat.id)
    if battle and battle["message_id"] == callback.message.message_id:
        return battle
    return None


@router.callback_query(F.data == "dbattle:accept")
async def dbattle_accept(callback: CallbackQuery, bot: Bot):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "pending":
        await callback.answer("This challenge is no longer active.", show_alert=True)
        return
    if callback.from_user.id != battle["p2"]["id"]:
        await callback.answer("Only the challenged player can answer.", show_alert=True)
        return

    battle["state"] = "drafting"
    battle["turn"] = random.choice([1, 2])
    _arm_battle_timer(bot, callback.message.chat.id, battle, BATTLE_TURN_SECONDS)
    await callback.message.edit_text(render_battle_card(battle), reply_markup=battle_pull_keyboard())
    await callback.answer("Challenge accepted!")


@router.callback_query(F.data == "dbattle:reject")
async def dbattle_reject(callback: CallbackQuery):
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "pending":
        await callback.answer("This challenge is no longer active.", show_alert=True)
        return
    if callback.from_user.id != battle["p2"]["id"]:
        await callback.answer("Only the challenged player can answer.", show_alert=True)
        return

    _end_battle(callback.message.chat.id, battle)
    await callback.message.edit_text(
        render_battle_card(battle, footer="❌ Challenge rejected."), reply_markup=None
    )
    await callback.answer()


@router.callback_query(F.data == "dbattle:pull")
async def dbattle_pull(callback: CallbackQuery, bot: Bot):
    chat_id = callback.message.chat.id
    battle = _get_battle_for(callback)
    if not battle or battle["state"] != "drafting":
        await callback.answer("This battle is no longer active.", show_alert=True)
        return

    turn = battle["turn"]
    player = battle["p1"] if turn == 1 else battle["p2"]
    if callback.from_user.id != player["id"]:
        await callback.answer("It's not your turn!", show_alert=True)
        return
    if battle["busy"]:
        await callback.answer()
        return

    battle["busy"] = True
    try:
        character = None
        taken = battle["pulls"][1]["char_id"] if battle["pulls"][1] else None
        for _ in range(5):  # both players never get the same character
            character = await db.get_random_character()
            if not character or character["char_id"] != taken:
                break
        if not character:
            await callback.answer("No characters in the database yet.", show_alert=True)
            return

        if ACTIVE_BATTLES.get(chat_id) is not battle:  # ended while we were fetching
            await callback.answer()
            return

        battle["pulls"][turn] = character
        rarity_display = RARITIES.get(character["rarity"], character["rarity"] or "—")
        try:
            await bot.send_photo(
                chat_id,
                photo=character["file_id"],
                caption=(
                    f"🎴 {_mention(player['id'], player['name'])} pulled "
                    f"<b>{html.escape(character['name'])}</b>\nRarity : {rarity_display}"
                ),
            )
        except Exception:
            pass

        if turn == 1:
            battle["turn"] = 2
            _arm_battle_timer(bot, chat_id, battle, BATTLE_TURN_SECONDS)
            await callback.message.edit_text(render_battle_card(battle), reply_markup=battle_pull_keyboard())
            await callback.answer()
        else:
            _end_battle(chat_id, battle)
            await callback.message.edit_text(
                render_battle_card(battle, footer="Turn : finished ✅"), reply_markup=None
            )
            await bot.send_message(chat_id, resolve_battle(battle))
            await callback.answer()
    finally:
        battle["busy"] = False


# ---------- /setstats (admin) — set a character's battle stats ----------

@router.message(Command("setstats"))
async def cmd_setstats(message: Message):
    if not is_admin(message.from_user.id):
        return

    parts = (message.text or "").split()[1:]
    usage = (
        "Usage: <code>/setstats &lt;ID&gt; P S D T I W Pr</code>\n"
        "Seven values from 0 to 3, in order: " + ", ".join(STAT_NAMES) + ".\n"
        "Example: <code>/setstats ABC12 3 2 3 3 3 3 3</code>"
    )
    if len(parts) != 8 or not all(x.isdigit() and 0 <= int(x) <= 3 for x in parts[1:]):
        await message.reply(usage)
        return

    char_id = parts[0].upper()
    character = await db.get_character(char_id)
    if not character:
        await message.reply(f"No character found with ID <b>{char_id}</b>.")
        return

    values = [int(x) for x in parts[1:]]
    await db.set_character_stats(char_id, ",".join(str(v) for v in values))
    await message.reply(f"✅ Stats saved for <b>{html.escape(character['name'])}</b>\n\n{_stat_block(values)}")
