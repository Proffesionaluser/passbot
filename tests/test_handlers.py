import re
import unittest

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from handlers import cmd_start
from states import VerifyStates


class TelegramCompatibleMessage:
    async def answer(self, text: str, *, parse_mode: str | None = None) -> None:
        if parse_mode == "MarkdownV2" and re.search(r"(?<!\\)!", text):
            raise ValueError("Telegram rejects an unescaped '!' in MarkdownV2")


class StartHandlerTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_reaches_email_state_with_valid_markdown(self) -> None:
        storage = MemoryStorage()
        state = FSMContext(
            storage=storage,
            key=StorageKey(bot_id=1, chat_id=2, user_id=3),
        )

        try:
            await cmd_start(TelegramCompatibleMessage(), state)

            self.assertEqual(
                await state.get_state(),
                VerifyStates.waiting_email.state,
            )
        finally:
            await storage.close()


if __name__ == "__main__":
    unittest.main()
