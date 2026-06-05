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
        "👋 *¡Bienvenido al Sistema de Credenciales Corporativas!*\n\n"
        "🔐 Para acceder a sus credenciales de acceso, por favor ingrese su correo electrónico corporativo:",
        parse_mode="MarkdownV2",
    )
    await state.set_state(VerifyStates.waiting_email)


# ─── /cancel ──────────────────────────────────────────────────────────────────

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ *Operación cancelada*\n\nPara comenzar nuevamente, use /start", parse_mode="MarkdownV2")


# ─── Step 1: email input ──────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_email)
async def process_email(message: Message, state: FSMContext) -> None:
    email = message.text.strip().lower()

    if "@" not in email or "." not in email.split("@")[-1]:
        await message.answer("❌ *Formato de correo inválido*\n\nPor favor, ingrese un correo electrónico válido:", parse_mode="MarkdownV2")
        return

    await message.answer("🔄 *Verificando información\.\.\.*", parse_mode="MarkdownV2")

    try:
        records = find_by_email(email)
    except Exception as e:
        logger.error("Sheet lookup error: %s", e)
        await message.answer("❌ *Error de conexión con el sistema*\n\nPor favor, inténtelo más tarde o contacte al administrador\.", parse_mode="MarkdownV2")
        await state.clear()
        return

    if not records:
        await message.answer(
            "❌ *Correo no encontrado*\n\n"
            "Este correo electrónico no está registrado en el sistema\. "
            "Por favor, contacte al administrador\.",
            parse_mode="MarkdownV2"
        )
        await state.clear()
        return

    active_records = [r for r in records if is_active(r)]
    if not active_records:
        await message.answer(
            "⛔ *Cuenta inactiva*\n\n"
            "Su cuenta se encuentra desactivada\. Por favor, contacte al administrador\.",
            parse_mode="MarkdownV2",
        )
        await state.clear()
        return

    try:
        name = get_fullname_for_email(email)
    except Exception as e:
        logger.error("Failed to fetch full name for %s: %s", email, e)
        name = ""

    code = create_otp(message.from_user.id, email)

    sent = await send_otp(email, code, name)
    if not sent:
        await message.answer(
            "❌ *Error al enviar el código*\n\n"
            "No se pudo enviar el código de verificación\. "
            "Por favor, inténtelo más tarde o contacte al administrador\.",
            parse_mode="MarkdownV2"
        )
        await state.clear()
        return

    await state.set_state(VerifyStates.waiting_otp)
    await message.answer(
        f"📧 *Código de verificación enviado*\n\n"
        f"📬 Se ha enviado un código de 6 dígitos a: `{email}`\n\n"
        f"🔢 Por favor, ingrese el código recibido:\n"
        f"_\(El código es válido por 5 minutos\)_",
        parse_mode="MarkdownV2",
    )


# ─── Step 2: OTP input ────────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_otp)
async def process_otp(message: Message, state: FSMContext) -> None:
    valid, email = verify_otp(message.from_user.id, message.text.strip())

    if not valid:
        await message.answer(
            "❌ *Código incorrecto o expirado*\n\n"
            "🔄 Para intentar nuevamente, use: /start",
            parse_mode="MarkdownV2"
        )
        await state.clear()
        return

    try:
        logins = get_logins_for_email(email)
    except Exception as e:
        logger.error("Failed to fetch logins for %s: %s", email, e)
        await message.answer(
            "❌ *Error al obtener credenciales*\n\n"
            "No se pudieron recuperar sus credenciales\. "
            "Por favor, inténtelo más tarde o contacte al administrador\.",
            parse_mode="MarkdownV2",
        )
        await state.clear()
        return

    try:
        save_telegram_id(email, message.from_user.id)
    except Exception as e:
        logger.warning("Could not save telegram_id: %s", e)

    if not logins:
        await message.answer(
            "✅ *Verificación completada*\n\n"
            "⚠️ No se encontraron credenciales para su cuenta\. "
            "Por favor, contacte al administrador\.",
            parse_mode="MarkdownV2"
        )
        await state.clear()
        return

    lines = "\n".join([f"• `{login}`" for login in logins])
    await message.answer(
        f"✅ *¡Verificación exitosa\!*\n\n"
        f"🔑 *Sus credenciales de acceso:*\n\n{lines}\n\n"
        f"🔒 _Mantenga esta información segura y no la comparta\._",
        parse_mode="MarkdownV2",
    )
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

    try:
        kicked, failed, skipped = await kick_inactive_users(bot)
    except Exception as e:
        logger.error("kick_inactive command failed: %s", e)
        await status_msg.edit_text(
            "❌ *Error al procesar usuarios*\n\n"
            "No se pudo obtener la lista de usuarios inactivos\. "
            "Revise los logs para más detalles\.",
            parse_mode="MarkdownV2",
        )
        return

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
    inactive = get_inactive_with_tg_id()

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
