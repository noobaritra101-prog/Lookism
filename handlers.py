from datetime import datetime, timedelta

from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InputMediaPhoto,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)

import database as db
from config import (
    STARTERS,
    MAIN_GROUP_LINK,
    BOT_LINK,
    BOT_USERNAME,
    DAILY_REWARD,
    DAILY_BIO_BONUS,
    DAILY_COOLDOWN_HOURS,
    is_admin,
)

router = Router()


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
