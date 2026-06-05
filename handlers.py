import logging
from aiogram import Router, Bot
from aiogram.types import Message
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext

from config import ADMIN_IDS, CHANNEL_ID, COL_TG_ID
from states import VerifyStates
from sheets import get_user_data, save_telegram_id, get_inactive_with_tg_id
from email_utils import create_otp, verify_otp, send_otp
from utils import normalize_email, is_valid_email, reply_md, reply_md_clear

logger = logging.getLogger(__name__)
router = Router()


# ─── /start ───────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await reply_md(
        message,
        "👋 *¡Bienvenido al Sistema de Credenciales Corporativas!*\n\n"
        "🔐 Para acceder a sus credenciales de acceso, por favor ingrese su correo electrónico corporativo:",
    )
    await state.set_state(VerifyStates.waiting_email)


# ─── /cancel ──────────────────────────────────────────────────────────────────

@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await reply_md_clear(
        message, state,
        "❌ *Operación cancelada*\n\nPara comenzar nuevamente, use /start",
    )


# ─── Step 1: email input ──────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_email)
async def process_email(message: Message, state: FSMContext) -> None:
    email = normalize_email(message.text.strip())

    if not is_valid_email(email):
        await reply_md(message, "❌ *Formato de correo inválido*\n\nPor favor, ingrese un correo electrónico válido:")
        return

    await reply_md(message, "🔄 *Verificando información\\.\\.\\.*")

    try:
        user = get_user_data(email)
    except Exception as e:
        logger.error("Sheet lookup error: %s", e)
        await reply_md_clear(
            message, state,
            "❌ *Error de conexión con el sistema*\n\nPor favor, inténtelo más tarde o contacte al administrador\\.",
        )
        return

    if not user.is_registered:
        await reply_md_clear(
            message, state,
            "❌ *Correo no encontrado*\n\n"
            "Este correo electrónico no está registrado en el sistema\\. "
            "Por favor, contacte al administrador\\.",
        )
        return

    if not user.has_active:
        await reply_md_clear(
            message, state,
            "⛔ *Cuenta inactiva*\n\n"
            "Su cuenta se encuentra desactivada\\. Por favor, contacte al administrador\\.",
        )
        return

    code = create_otp(message.from_user.id, email)

    sent = await send_otp(email, code, user.fullname)
    if not sent:
        await reply_md_clear(
            message, state,
            "❌ *Error al enviar el código*\n\n"
            "No se pudo enviar el código de verificación\\. "
            "Por favor, inténtelo más tarde o contacte al administrador\\.",
        )
        return

    await state.set_state(VerifyStates.waiting_otp)
    await reply_md(
        message,
        f"📧 *Código de verificación enviado*\n\n"
        f"📬 Se ha enviado un código de 6 dígitos a: `{email}`\n\n"
        f"🔢 Por favor, ingrese el código recibido:\n"
        f"_\\(El código es válido por 5 minutos\\)_",
    )


# ─── Step 2: OTP input ────────────────────────────────────────────────────────

@router.message(VerifyStates.waiting_otp)
async def process_otp(message: Message, state: FSMContext) -> None:
    valid, email = verify_otp(message.from_user.id, message.text.strip())

    if not valid:
        await reply_md_clear(
            message, state,
            "❌ *Código incorrecto o expirado*\n\n"
            "🔄 Para intentar nuevamente, use: /start",
        )
        return

    logins = get_user_data(email).logins

    try:
        save_telegram_id(email, message.from_user.id)
    except Exception as e:
        logger.warning("Could not save telegram_id: %s", e)

    if not logins:
        await reply_md_clear(
            message, state,
            "✅ *Verificación completada*\n\n"
            "⚠️ No se encontraron credenciales para su cuenta\\. "
            "Por favor, contacte al administrador\\.",
        )
        return

    lines = "\n".join([f"• `{login}`" for login in logins])
    await reply_md_clear(
        message, state,
        f"✅ *¡Verificación exitosa\\!*\n\n"
        f"🔑 *Sus credenciales de acceso:*\n\n{lines}\n\n"
        f"🔒 _Mantenga esta información segura y no la comparta\\._",
    )


# ─── Admin: /kick_inactive ────────────────────────────────────────────────────

@router.message(Command("kick_inactive"))
async def cmd_kick_inactive(message: Message, bot: Bot) -> None:
    if message.from_user.id not in ADMIN_IDS:
        await reply_md(message, "⛔ *Acceso denegado*\n\nNo tiene permisos para ejecutar este comando\\.")
        return

    if not CHANNEL_ID:
        await reply_md(message, "❌ *Error de configuración*\n\nCHANNEL_ID no está configurado\\.")
        return

    status_msg = await reply_md(message, "🔄 *Procesando usuarios inactivos\\.\\.\\.*")
    kicked, failed, skipped = await kick_inactive_users(bot)

    await status_msg.edit_text(
        f"✅ *¡Proceso completado\\!*\n\n"
        f"📊 **Estadísticas:**\n"
        f"• Usuarios removidos: *{kicked}*\n"
        f"• Sin Telegram ID \\(omitidos\\): *{skipped}*\n"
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
