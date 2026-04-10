import logging
from aiogram import Router, Bot
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS, CHANNEL_ID, COL_TG_ID
from states import VerifyStates
from sheets import (
    find_by_email,
    is_active,
    get_logins_for_email,
    get_fullname_for_email,
    save_telegram_id,
    get_inactive_with_tg_id,
)
from email_utils import create_otp, verify_otp, send_otp

logger = logging.getLogger(__name__)
router = Router()


# ─── /start ───────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👋 *Вітаю\!*\n\n"
        "Введіть вашу корпоративну пошту для отримання облікових даних:",
        parse_mode="MarkdownV2",
    )
    await state.set_state(VerifyStates.waiting_email)


# ─── /cancel ──────────────────────────────────────────────────────────────────

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ Скасовано. Щоб почати знову — /start")


# ─── Step 1: email input ──────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_email)
async def process_email(message: Message, state: FSMContext) -> None:
    email = message.text.strip().lower()

    if "@" not in email or "." not in email.split("@")[-1]:
        await message.answer("❌ Невірний формат email. Спробуйте ще раз:")
        return

    await message.answer("🔄 Перевірка...")

    try:
        records = find_by_email(email)
    except Exception as e:
        logger.error("Sheet lookup error: %s", e)
        await message.answer("❌ Помилка з'єднання з таблицею. Спробуйте пізніше.")
        await state.clear()
        return

    if not records:
        await message.answer(
            "❌ Цей email не знайдено в системі.\n"
            "Зверніться до адміністратора."
        )
        await state.clear()
        return

    active_records = [r for r in records if is_active(r)]
    if not active_records:
        await message.answer(
            "⛔ Ваш акаунт *неактивний*.\n"
            "Зверніться до адміністратора.",
            parse_mode="Markdown",
        )
        await state.clear()
        return

    name = get_fullname_for_email(email)
    code = create_otp(message.from_user.id, email)

    sent = await send_otp(email, code, name)
    if not sent:
        await message.answer(
            "❌ Не вдалося відправити код на пошту.\n"
            "Спробуйте пізніше або зверніться до адміністратора."
        )
        await state.clear()
        return

    await state.set_state(VerifyStates.waiting_otp)
    await message.answer(
        f"📧 Код підтвердження відправлено на `{email}`\n\n"
        "Введіть 6\-значний код із листа:\n"
        "_\(код дійсний 5 хвилин\)_",
        parse_mode="MarkdownV2",
    )


# ─── Step 2: OTP input ────────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_otp)
async def process_otp(message: Message, state: FSMContext) -> None:
    valid, email = verify_otp(message.from_user.id, message.text.strip())

    if not valid:
        await message.answer(
            "❌ Невірний або прострочений код.\n"
            "Почніть заново: /start"
        )
        await state.clear()
        return

    logins = get_logins_for_email(email)

    try:
        save_telegram_id(email, message.from_user.id)
    except Exception as e:
        logger.warning("Could not save telegram_id: %s", e)

    if not logins:
        await message.answer(
            "✅ Верифікацію пройдено, але логінів для вашого акаунту не знайдено.\n"
            "Зверніться до адміністратора."
        )
        await state.clear()
        return

    lines = "\n".join([f"• `{login}`" for login in logins])
    await message.answer(
        f"✅ *Верифікацію пройдено\!*\n\n"
        f"🔑 Ваші логіни:\n{lines}",
        parse_mode="MarkdownV2",
    )
    await state.clear()


# ─── Admin: /kick_inactive ────────────────────────────────────────────────────

@router.message(Command("kick_inactive"))
async def cmd_kick_inactive(message: Message, bot: Bot) -> None:
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас немає доступу до цієї команди.")
        return

    if not CHANNEL_ID:
        await message.answer("❌ CHANNEL_ID не налаштовано у .env")
        return

    status_msg = await message.answer("🔄 Виконую кік неактивних користувачів...")
    kicked, failed, skipped = await kick_inactive_users(bot)

    await status_msg.edit_text(
        f"✅ *Готово\!*\n\n"
        f"• Видалено з каналу: *{kicked}*\n"
        f"• Без Telegram ID \(пропущено\): *{skipped}*\n"
        f"• Помилок: *{failed}*",
        parse_mode="MarkdownV2",
    )


# ─── Shared kick logic (used by scheduler too) ────────────────────────────────

async def kick_inactive_users(bot: Bot) -> tuple[int, int, int]:
    try:
        inactive = get_inactive_with_tg_id()
    except Exception as e:
        logger.error("Failed to fetch inactive users: %s", e)
        return 0, 0, 0

    kicked = failed = skipped = 0

    for record in inactive:
        tg_id = record.get(COL_TG_ID)
        if not tg_id:
            skipped += 1
            continue
        try:
            await bot.ban_chat_member(chat_id=CHANNEL_ID, user_id=int(tg_id))
            await bot.unban_chat_member(chat_id=CHANNEL_ID, user_id=int(tg_id))
            kicked += 1
            logger.info("Kicked user tg_id=%s from channel", tg_id)
        except Exception as e:
            logger.warning("Could not kick tg_id=%s: %s", tg_id, e)
            failed += 1

    return kicked, failed, skipped
