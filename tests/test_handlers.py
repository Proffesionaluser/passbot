import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

import handlers
from handlers import cmd_start, process_otp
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


class CapturingOtpMessage:
    def __init__(self) -> None:
        self.text = "123456"
        self.from_user = SimpleNamespace(id=42)
        self.answers: list[dict[str, str | None]] = []

    async def answer(self, text: str, *, parse_mode: str | None = None) -> None:
        self.answers.append({"text": text, "parse_mode": parse_mode})


class ClearingState:
    def __init__(self) -> None:
        self.cleared = False

    async def clear(self) -> None:
        self.cleared = True


class CredentialResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_response_contains_every_full_credential_safely(self) -> None:
        credentials = [
            {
                "link": "https://crm.example.test/login?team=005&lang=co",
                "login": "005_<co>&",
                "password": 'p<ass>&"',
            },
            {
                "link": "https://crm.example.test/second",
                "login": "second_login",
                "password": "second_password",
            },
            {
                "link": "https://crm.example.test/third",
                "login": "third_login",
                "password": "third_password",
            },
        ]
        message = CapturingOtpMessage()
        state = ClearingState()

        with (
            patch.object(handlers, "verify_otp", return_value=(True, "operator@example.com")),
            patch.object(
                handlers,
                "get_credentials_for_email",
                return_value=credentials,
            ),
            patch.object(handlers, "save_telegram_id"),
        ):
            await process_otp(message, state)

        self.assertEqual(len(message.answers), 1)
        response = message.answers[0]
        self.assertEqual(response["parse_mode"], "HTML")
        self.assertIn("Enlace", response["text"])
        self.assertIn("Usuario", response["text"])
        self.assertIn("Contraseña", response["text"])
        self.assertIn("team=005&amp;lang=co", response["text"])
        self.assertIn("005_&lt;co&gt;&amp;", response["text"])
        self.assertIn("p&lt;ass&gt;&amp;&quot;", response["text"])
        self.assertEqual(response["text"].count("<b>Credencial "), 3)
        self.assertTrue(state.cleared)

    async def test_long_credential_response_is_split_at_telegram_limit(self) -> None:
        credentials = [
            {
                "link": f"https://crm.example.test/operators/{index:03d}/dashboard?region=colombia",
                "login": f"operator_{index:03d}_logistic",
                "password": f"password_{index:03d}_with_a_safe_test_value",
            }
            for index in range(60)
        ]
        message = CapturingOtpMessage()
        state = ClearingState()

        with (
            patch.object(handlers, "verify_otp", return_value=(True, "operator@example.com")),
            patch.object(handlers, "get_credentials_for_email", return_value=credentials),
            patch.object(handlers, "save_telegram_id"),
        ):
            await process_otp(message, state)

        self.assertGreater(len(message.answers), 1)
        self.assertTrue(
            all(len(answer["text"]) <= 4096 for answer in message.answers)
        )
        self.assertTrue(
            all(answer["parse_mode"] == "HTML" for answer in message.answers)
        )
        combined = "\n".join(answer["text"] for answer in message.answers)
        self.assertIn("operator_000_logistic", combined)
        self.assertIn("operator_059_logistic", combined)
        self.assertTrue(state.cleared)

    async def test_invalid_link_is_rendered_as_escaped_text_not_an_anchor(self) -> None:
        credentials = [
            {
                "link": 'javascript:alert("<test>")',
                "login": "operator_login",
                "password": "operator_password",
            }
        ]
        message = CapturingOtpMessage()
        state = ClearingState()

        with (
            patch.object(handlers, "verify_otp", return_value=(True, "operator@example.com")),
            patch.object(handlers, "get_credentials_for_email", return_value=credentials),
            patch.object(handlers, "save_telegram_id"),
        ):
            await process_otp(message, state)

        response_text = message.answers[0]["text"]
        self.assertNotIn("<a href=", response_text)
        self.assertIn(
            "javascript:alert(&quot;&lt;test&gt;&quot;)",
            response_text,
        )

    def test_malformed_http_links_are_not_rendered_as_anchors(self) -> None:
        malformed_links = [
            "https://example.com:bad/path",
            "https://exa mple.com/path",
            "https://.",
            "https://example.com/path\nsecond-line",
        ]

        for link in malformed_links:
            with self.subTest(link=link):
                block = handlers._format_credential(
                    {
                        "link": link,
                        "login": "operator_login",
                        "password": "operator_password",
                    },
                    1,
                )
                self.assertNotIn("<a href=", block)


if __name__ == "__main__":
    unittest.main()


class LanguageTests(unittest.IsolatedAsyncioTestCase):
    def _message(self, language_code, text="/start"):
        answers = []

        class Msg:
            async def answer(self, body, *, parse_mode=None):
                if parse_mode == "MarkdownV2" and re.search(r"(?<!\\)[!.(-]", re.sub(r"`[^`]*`", "", body)):
                    raise ValueError("unescaped MarkdownV2 character")
                answers.append(body)

        msg = Msg()
        msg.text = text
        msg.from_user = SimpleNamespace(id=7, language_code=language_code)
        return msg, answers

    async def _state(self):
        storage = MemoryStorage()
        return storage, FSMContext(storage=storage, key=StorageKey(bot_id=1, chat_id=7, user_id=7))

    async def test_spanish_and_unknown_telegram_keep_spanish(self) -> None:
        for code in ("es", "es-MX", None, "ru"):
            storage, state = await self._state()
            msg, answers = self._message(code)
            await cmd_start(msg, state)
            self.assertIn("Bienvenido", answers[0])
            self.assertEqual((await state.get_data())["lang"], "es")
            await storage.close()

    async def test_asian_and_english_telegram_get_english(self) -> None:
        for code in ("en", "fil", "tl", "id", "th"):
            storage, state = await self._state()
            msg, answers = self._message(code)
            await cmd_start(msg, state)
            self.assertIn("Welcome", answers[0])
            await storage.close()

    async def test_sheet_language_column_overrides_telegram_and_reaches_the_email(self) -> None:
        storage, state = await self._state()
        msg, answers = self._message("es")
        await cmd_start(msg, state)
        msg.text = "op178@example.com"
        sent = {}

        async def fake_send(email, code, name, lang):
            sent["lang"] = lang
            return True

        with (
            patch.object(handlers, "find_by_email", return_value=[{"Language": "EN", "Inactive": ""}]),
            patch.object(handlers, "is_active", return_value=True),
            patch.object(handlers, "get_fullname_for_email", return_value="Op"),
            patch.object(handlers, "send_otp", side_effect=fake_send),
        ):
            await handlers.process_email(msg, state)
        self.assertEqual(sent["lang"], "en")
        self.assertIn("Verification code sent", answers[-1])
        self.assertIn("op178@example.com", answers[-1])

        msg.text = "123456"
        with (
            patch.object(handlers, "verify_otp", return_value=(True, "op178@example.com")),
            patch.object(handlers, "get_credentials_for_email",
                         return_value=[{"link": "https://hrm.example/lms", "login": "op178_ph", "password": "x"}]),
            patch.object(handlers, "save_telegram_id"),
        ):
            await process_otp(msg, state)
        self.assertIn("Your login details", answers[-1])
        self.assertIn("Password", answers[-1])
        await storage.close()

    async def test_unknown_email_in_english(self) -> None:
        storage, state = await self._state()
        msg, answers = self._message("en")
        await cmd_start(msg, state)
        msg.text = "nobody@example.com"
        with patch.object(handlers, "find_by_email", return_value=[]):
            await handlers.process_email(msg, state)
        self.assertIn("Email not found", answers[-1])
        await storage.close()
