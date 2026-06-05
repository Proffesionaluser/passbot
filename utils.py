"""Shared utility helpers used across the bot."""

from aiogram.types import Message
from aiogram.fsm.context import FSMContext


PARSE_MODE = "MarkdownV2"


def normalize_email(email: str) -> str:
    """Lowercase and strip an email address."""
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """Basic email format validation."""
    return "@" in email and "." in email.split("@")[-1]


async def reply_md(message: Message, text: str) -> Message:
    """Send a MarkdownV2 reply (shortcut to avoid repeating parse_mode)."""
    return await message.answer(text, parse_mode=PARSE_MODE)


async def reply_md_clear(message: Message, state: FSMContext, text: str) -> None:
    """Send a MarkdownV2 reply and clear FSM state — used for terminal responses."""
    await message.answer(text, parse_mode=PARSE_MODE)
    await state.clear()
