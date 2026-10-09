import logging
from html import escape
from urllib.parse import urlparse
from aiogram import Router, Bot
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS, CHANNEL_ID, COL_LANG, COL_TG_ID
from states import VerifyStates
from sheets import (
    find_by_email,
    is_active,
    get_credentials_for_email,
    get_fullname_for_email,
    save_telegram_id,
    get_inactive_with_tg_id,
)
from email_utils import create_otp, verify_otp, send_otp
from texts import DEFAULT_LANG, TEXT, sheet_lang, telegram_lang

logger = logging.getLogger(__name__)
router = Router()
TELEGRAM_MESSAGE_LIMIT = 4096



def _start_lang(message: Message) -> str:
    user = getattr(message, "from_user", None)
    return telegram_lang(getattr(user, "language_code", None))


async def _lang(state: FSMContext) -> str:
    get_data = getattr(state, "get_data", None)
    data = await get_data() if get_data else {}
    return data.get("lang") or DEFAULT_LANG


def _is_valid_http_url(value: str) -> bool:
    if not value or "\\" in value:
        return False
    if any(character.isspace() or ord(character) < 32 for character in value):
        return False

    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
        port = parsed.port
    except (UnicodeError, ValueError):
        return False

    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not hostname
        or (port is not None and port == 0)
    ):
        return False

    try:
        ascii_hostname = hostname.encode("idna").decode("ascii")
    except UnicodeError:
        return False

    if len(ascii_hostname) > 253 or ascii_hostname.startswith(".") or ascii_hostname.endswith("."):
        return False

    return all(
        label
        and len(label) <= 63
        and not label.startswith("-")
        and not label.endswith("-")
        and all(character.isalnum() or character == "-" for character in label)
        for label in ascii_hostname.split(".")
    )


def _format_credential(credential: dict[str, str], index: int, lang: str = DEFAULT_LANG) -> str:
    t = TEXT[lang]
    link = str(credential.get("link", "")).strip()
    login = str(credential.get("login", "")).strip()
    password = str(credential.get("password", "")).strip()
    if _is_valid_http_url(link):
        link_value = f'<a href="{escape(link, quote=True)}">{escape(link)}</a>'
    elif link:
        link_value = escape(link)
    else:
        link_value = "—"

    return (
        f"<b>{t['cred_title']} {index}:</b>\n"
        f"🔗 {t['cred_link']}: {link_value}\n"
        f"👤 {t['cred_login']}: <code>{escape(login)}</code>\n"
        f"🔐 {t['cred_password']}: <code>{escape(password)}</code>"
    )


def _credential_messages(credentials: list[dict[str, str]], lang: str = DEFAULT_LANG) -> list[str]:
    header, footer = TEXT[lang]["cred_header"], TEXT[lang]["cred_footer"]
    blocks = [
        _format_credential(credential, index, lang)
        for index, credential in enumerate(credentials, start=1)
    ]
    messages: list[str] = []
    current_blocks: list[str] = []

    for block in blocks:
        candidate_blocks = [*current_blocks, block]
        candidate = (
            header
            + "\n\n".join(candidate_blocks)
            + footer
        )
        if len(candidate) <= TELEGRAM_MESSAGE_LIMIT:
            current_blocks = candidate_blocks
            continue

        if not current_blocks:
            raise ValueError("A single credential exceeds Telegram's message limit")

        messages.append(
            header
            + "\n\n".join(current_blocks)
            + footer
        )
        current_blocks = [block]

    if current_blocks:
        final_message = (
            header
            + "\n\n".join(current_blocks)
            + footer
        )
        if len(final_message) > TELEGRAM_MESSAGE_LIMIT:
            raise ValueError("A single credential exceeds Telegram's message limit")
        messages.append(final_message)

    return messages


# ─── /start ───────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    lang = _start_lang(message)
    await message.answer(TEXT[lang]["start"], parse_mode="MarkdownV2")
    await state.set_state(VerifyStates.waiting_email)
    await state.update_data(lang=lang)


# ─── /cancel ──────────────────────────────────────────────────────────────────

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    lang = await _lang(state)
    await state.clear()
    await message.answer(TEXT[lang]["cancel"], parse_mode="MarkdownV2")


# ─── Step 1: email input ──────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_email)
async def process_email(message: Message, state: FSMContext) -> None:
    email = message.text.strip().lower()
    lang = await _lang(state)
    t = TEXT[lang]

    if "@" not in email or "." not in email.split("@")[-1]:
        await message.answer(t["bad_email"], parse_mode="MarkdownV2")
        return

    await message.answer(t["checking"], parse_mode="MarkdownV2")

    try:
        records = find_by_email(email)
    except Exception as e:
        logger.error("Sheet lookup error: %s", e)
        await message.answer(t["sheet_error"], parse_mode="MarkdownV2")
        await state.clear()
        return

    if not records:
        await message.answer(t["not_found"], parse_mode="MarkdownV2")
        await state.clear()
        return

    # The row's language column (Asia rows: en) beats the Telegram language.
    row_lang = next((sheet_lang(r.get(COL_LANG)) for r in records if sheet_lang(r.get(COL_LANG))), None)
    if row_lang and row_lang != lang:
        lang, t = row_lang, TEXT[row_lang]
        await state.update_data(lang=lang)

    active_records = [r for r in records if is_active(r)]
    if not active_records:
        await message.answer(t["inactive"], parse_mode="MarkdownV2")
        await state.clear()
        return

    name = get_fullname_for_email(email)
    code = create_otp(message.from_user.id, email)

    sent = await send_otp(email, code, name, lang)
    if not sent:
        await message.answer(t["send_failed"], parse_mode="MarkdownV2")
        await state.clear()
        return

    await state.set_state(VerifyStates.waiting_otp)
    await message.answer(t["code_sent"].format(email=email), parse_mode="MarkdownV2")


# ─── Step 2: OTP input ────────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_otp)
async def process_otp(message: Message, state: FSMContext) -> None:
    valid, email = verify_otp(message.from_user.id, message.text.strip())
    lang = await _lang(state)
    t = TEXT[lang]

    if not valid:
        await message.answer(t["bad_code"], parse_mode="MarkdownV2")
        await state.clear()
        return

    credentials = get_credentials_for_email(email)

    try:
        save_telegram_id(email, message.from_user.id)
    except Exception as e:
        logger.warning("Could not save telegram_id: %s", e)

    if not credentials:
        await message.answer(t["no_credentials"], parse_mode="MarkdownV2")
        await state.clear()
        return

    try:
        response_messages = _credential_messages(credentials, lang)
    except ValueError as error:
        logger.error("Could not format credentials: %s", error)
        await message.answer(t["format_error"], parse_mode="MarkdownV2")
        await state.clear()
        return

    for response_message in response_messages:
        await message.answer(response_message, parse_mode="HTML")
    await state.clear()


# ─── Admin: /kick_inactive ────────────────────────────────────────────────────

@router.message(Command("kick_inactive"))
async def cmd_kick_inactive(message: Message, bot: Bot) -> None:
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ *Acceso denegado*\n\nNo tiene permisos para ejecutar este comando\.", parse_mode="MarkdownV2")
        return

    if not CHANNEL_ID:
        await message.answer("❌ *Error de configuración*\n\nCHANNEL_ID no está configurado\.", parse_mode="MarkdownV2")
        return

    status_msg = await message.answer("🔄 *Procesando usuarios inactivos\.\.\.*", parse_mode="MarkdownV2")
    kicked, failed, skipped = await kick_inactive_users(bot)

    await status_msg.edit_text(
        f"✅ *¡Proceso completado\!*\n\n"
        f"📊 **Estadísticas:**\n"
        f"• Usuarios removidos: *{kicked}*\n"
        f"• Sin Telegram ID \(omitidos\): *{skipped}*\n"
        f"• Errores: *{failed}*",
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
