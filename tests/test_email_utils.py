import re
import unittest
from types import SimpleNamespace
from html.parser import HTMLParser
from unittest.mock import patch

import email_utils


class _FakeResponse:
    status_code = 200


class _CapturingAsyncClient:
    payload = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def post(self, url, headers, json):
        type(self).payload = json
        return _FakeResponse()


class _CodeContainerParser(HTMLParser):
    def __init__(self, code):
        super().__init__()
        self.code = code
        self.stack = []
        self.code_ancestors = None

    def handle_starttag(self, tag, attrs):
        self.stack.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if self.code in data:
            self.code_ancestors = list(self.stack)


class OtpEmailCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def _capture_payload(self, code="654321"):
        _CapturingAsyncClient.payload = None
        with patch.object(email_utils.httpx, "AsyncClient", _CapturingAsyncClient):
            sent = await email_utils.send_otp("operator@example.com", code, "Alex")
        self.assertTrue(sent)
        self.assertIsNotNone(_CapturingAsyncClient.payload)
        return _CapturingAsyncClient.payload

    async def test_email_has_plain_text_fallback_with_otp(self):
        payload = await self._capture_payload()

        self.assertIn("text", payload)
        self.assertIn("654321", payload["text"])

    async def test_code_container_keeps_solid_background_without_gradients(self):
        payload = await self._capture_payload()
        html_without_gradients = re.sub(
            r"background(?:-image)?\s*:\s*linear-gradient\([^;]+;?",
            "",
            payload["html"],
            flags=re.IGNORECASE,
        )
        parser = _CodeContainerParser("654321")
        parser.feed(html_without_gradients)

        self.assertIsNotNone(parser.code_ancestors)
        code_container = parser.code_ancestors[-2]
        _, attributes = code_container
        style = attributes.get("style", "").lower()
        self.assertTrue(
            attributes.get("bgcolor") or "background-color:" in style,
            "OTP container needs a solid background fallback when gradients are removed",
        )


if __name__ == "__main__":
    unittest.main()


class EnglishEmailTests(unittest.IsolatedAsyncioTestCase):
    async def test_english_email_has_english_subject_and_code(self):
        captured = {}

        class Client:
            def __init__(self, *a, **k): pass
            async def __aenter__(self): return self
            async def __aexit__(self, *a): return False
            async def post(self, url, headers=None, json=None):
                captured.update(json)
                return SimpleNamespace(status_code=200, text="ok")

        with patch.object(email_utils.httpx, "AsyncClient", Client):
            self.assertTrue(await email_utils.send_otp("a@example.com", "123456", "Op", "en"))
        self.assertEqual(captured["subject"], "🔐 Verification Code - Credentials System")
        self.assertIn("Hello, Op", captured["text"])
        self.assertIn("123456", captured["html"])
        self.assertNotIn("Su código", captured["html"])
