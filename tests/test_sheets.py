import importlib
import os
import unittest
from unittest.mock import patch

import config
import sheets


class FakeSpreadsheet:
    def __init__(self, worksheet_result: object) -> None:
        self.worksheet_result = worksheet_result
        self.requested_title: str | None = None

    def worksheet(self, title: str) -> object:
        self.requested_title = title
        return self.worksheet_result


class FakeGspreadClient:
    def __init__(self, spreadsheet: FakeSpreadsheet) -> None:
        self.spreadsheet = spreadsheet

    def open_by_key(self, spreadsheet_id: str) -> FakeSpreadsheet:
        return self.spreadsheet


class WorksheetConfigurationTests(unittest.TestCase):
    def tearDown(self) -> None:
        importlib.reload(config)
        importlib.reload(sheets)

    def test_worksheet_name_comes_from_environment(self) -> None:
        worksheet_result = object()
        spreadsheet = FakeSpreadsheet(worksheet_result)
        client = FakeGspreadClient(spreadsheet)

        with patch.dict(os.environ, {"SHEET_NAME": "Аркуш1"}):
            importlib.reload(config)
            configured_sheets = importlib.reload(sheets)

            with (
                patch.object(
                    configured_sheets,
                    "_get_credentials",
                    return_value=object(),
                ),
                patch.object(
                    configured_sheets.gspread,
                    "authorize",
                    return_value=client,
                ),
            ):
                worksheet = configured_sheets._get_worksheet()

        self.assertIs(worksheet, worksheet_result)
        self.assertEqual(spreadsheet.requested_title, "Аркуш1")


class FakeWorksheet:
    def __init__(self, values: list[list[str]], fail_read: bool = False) -> None:
        self.values = values
        self.fail_read = fail_read
        self.updates: list[tuple[int, int, str]] = []

    def get_all_values(self) -> list[list[str]]:
        if self.fail_read:
            raise RuntimeError("read failed")
        return self.values

    def get_all_records(self) -> list[dict]:
        if self.fail_read:
            raise RuntimeError("read failed")
        headers, *rows = self.values
        return [dict(zip(headers, row + [""] * (len(headers) - len(row)))) for row in rows]

    def update_cell(self, row: int, col: int, value: str) -> None:
        self.updates.append((row, col, value))


class MultiSheetClient:
    """open_by_key(id).worksheet(tab) -> worksheets[(id, tab)]; unknown -> error."""

    def __init__(self, worksheets: dict[tuple[str, str], FakeWorksheet]) -> None:
        self.worksheets = worksheets

    def open_by_key(self, spreadsheet_id: str) -> object:
        client = self

        class _Spreadsheet:
            def worksheet(self, title: str) -> FakeWorksheet:
                try:
                    return client.worksheets[(spreadsheet_id, title)]
                except KeyError:
                    raise RuntimeError(f"no access to {spreadsheet_id}/{title}")

        return _Spreadsheet()


class ExtraSpreadsheetsTests(unittest.TestCase):
    HEADERS = ["email", "login", "Password", "Inactive"]

    def setUp(self) -> None:
        self.main = FakeWorksheet([self.HEADERS, ["latam@example.com", "op1_mx", "p1", ""]])
        self.asia = FakeWorksheet(
            [self.HEADERS + ["telegram_id"], ["asia@example.com", "op31_id", "p2", ""],
             ["asia-old@example.com", "op9_th", "p3", "yes", "555"]]
        )
        self.patches = [
            patch.object(sheets, "SPREADSHEET_ID", "MAIN"),
            patch.object(sheets, "SHEET_NAME", "Аркуш1"),
            patch.object(sheets, "EXTRA_SPREADSHEETS", [("ASIA", "Asia"), ("GONE", "Аркуш1")]),
            patch.object(sheets, "COL_STATUS", "Inactive"),
            patch.object(sheets, "COL_TG_ID", "telegram_id"),
            patch.object(sheets, "_get_credentials", return_value=object()),
            patch.object(
                sheets.gspread,
                "authorize",
                return_value=MultiSheetClient(
                    {("MAIN", "Аркуш1"): self.main, ("ASIA", "Asia"): self.asia}
                ),
            ),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self.patches):
            p.stop()

    def test_env_parsing_defaults_tab_to_sheet_name(self) -> None:
        self.assertEqual(
            config._parse_extra_spreadsheets(" A1:Asia , B2 ,, ", "Аркуш1"),
            [("A1", "Asia"), ("B2", "Аркуш1")],
        )
        self.assertEqual(config._parse_extra_spreadsheets("", "Аркуш1"), [])

    def test_lookup_finds_rows_in_extra_sheet_and_skips_broken_one(self) -> None:
        with self.assertLogs(sheets.logger, level="ERROR"):
            creds = sheets.get_credentials_for_email("ASIA@example.com")
        self.assertEqual([c["login"] for c in creds], ["op31_id"])

    def test_main_sheet_still_found(self) -> None:
        with self.assertLogs(sheets.logger, level="ERROR"):
            creds = sheets.get_credentials_for_email("latam@example.com")
        self.assertEqual([c["login"] for c in creds], ["op1_mx"])

    def test_unreadable_extra_sheet_is_skipped(self) -> None:
        self.asia.fail_read = True
        with self.assertLogs(sheets.logger, level="ERROR"):
            creds = sheets.get_credentials_for_email("latam@example.com")
        self.assertEqual([c["login"] for c in creds], ["op1_mx"])

    def test_main_sheet_failure_still_raises(self) -> None:
        self.main.fail_read = True
        with self.assertRaises(RuntimeError):
            sheets.find_by_email("latam@example.com")

    def test_save_telegram_id_writes_only_where_email_is(self) -> None:
        with self.assertLogs(sheets.logger, level="ERROR"):
            sheets.save_telegram_id("asia@example.com", 42)
        self.assertEqual(self.asia.updates, [(2, 5, "42")])
        # main sheet: column created as before, no row written
        self.assertEqual(self.main.updates, [(1, 5, "telegram_id")])

    def test_save_telegram_id_does_not_add_column_to_unrelated_extra(self) -> None:
        self.asia.values[0] = self.HEADERS  # no telegram_id column yet
        with self.assertLogs(sheets.logger, level="ERROR"):
            sheets.save_telegram_id("latam@example.com", 7)
        self.assertEqual(self.asia.updates, [])
        self.assertEqual(self.main.updates, [(1, 5, "telegram_id"), (2, 5, "7")])

    def test_inactive_users_collected_from_all_sheets(self) -> None:
        with self.assertLogs(sheets.logger, level="ERROR"):
            inactive = sheets.get_inactive_with_tg_id()
        self.assertEqual([r["login"] for r in inactive], ["op9_th"])
        self.assertEqual(inactive[0]["telegram_id"], 555)


class AccountStatusTests(unittest.TestCase):
    def test_blank_inactive_cell_means_account_is_active(self) -> None:
        with patch.object(sheets, "COL_STATUS", "Inactive"):
            self.assertTrue(sheets.is_active({"Inactive": ""}))

    def test_nonblank_inactive_cell_means_account_is_inactive(self) -> None:
        with patch.object(sheets, "COL_STATUS", "Inactive"):
            self.assertFalse(sheets.is_active({"Inactive": "yes"}))

    def test_missing_inactive_column_fails_closed(self) -> None:
        with patch.object(sheets, "COL_STATUS", "Inactive"):
            self.assertFalse(sheets.is_active({}))

    def test_active_value_column_keeps_existing_semantics(self) -> None:
        with (
            patch.object(sheets, "COL_STATUS", "Actual"),
            patch.object(sheets, "ACTIVE_VALUE", "active"),
        ):
            self.assertTrue(sheets.is_active({"Actual": " Active "}))
            self.assertFalse(sheets.is_active({"Actual": "inactive"}))


class CredentialLookupTests(unittest.TestCase):
    def test_active_rows_return_link_login_and_password(self) -> None:
        records = [
            {
                "email": "operator@example.com",
                "Inactive": "",
                "CRM/Dashboard": "https://crm.example.test/op-005",
                "login": "005_co_logistic",
                "Password": "secret-005",
            },
            {
                "email": "operator@example.com",
                "Inactive": "yes",
                "CRM/Dashboard": "https://crm.example.test/inactive",
                "login": "inactive_login",
                "Password": "inactive_password",
            },
        ]
        with (
            patch.object(sheets, "find_by_email", return_value=records),
            patch.object(sheets, "COL_STATUS", "Inactive"),
            patch.object(sheets, "COL_LOGIN", "login"),
            patch.object(sheets, "COL_LINK", "CRM/Dashboard"),
            patch.object(sheets, "COL_PASSWORD", "Password"),
        ):
            credentials = sheets.get_credentials_for_email("operator@example.com")

        self.assertEqual(
            credentials,
            [
                {
                    "link": "https://crm.example.test/op-005",
                    "login": "005_co_logistic",
                    "password": "secret-005",
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
