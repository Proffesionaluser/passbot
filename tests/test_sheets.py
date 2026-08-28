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


if __name__ == "__main__":
    unittest.main()
