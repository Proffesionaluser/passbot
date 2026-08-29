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
