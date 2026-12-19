import csv
from pathlib import Path
from typing import Any

import openpyxl

from pipeline.loaders.base import SpreadsheetParser
from pipeline.loaders.panini_flat import PaniniFlatSpreadsheetParser
from pipeline.loaders.topps_sectioned import ToppsSectionedSpreadsheetParser
from pipeline.universe.models import Card, Metadata, SubsetInfo, UnifiedChecklist


class SpreadsheetChecklistLoader:
    """
    Workbook reader + strategy router for `.xlsx`, `.xlsm`, and `.csv` checklists.
    Evaluates each worksheet tab independently through registered `SpreadsheetParser`
    strategies and merges the results into a single `UnifiedChecklist`.
    """

    def __init__(self, parsers: list[SpreadsheetParser] | None = None) -> None:
        self.parsers: list[SpreadsheetParser] = parsers or [
            PaniniFlatSpreadsheetParser(),
            ToppsSectionedSpreadsheetParser(),
        ]

    @staticmethod
    def _read_sheets(file_path: Path) -> list[tuple[str, list[list[str]]]]:
        suffix = file_path.suffix.lower()
        if suffix == ".csv":
            rows: list[list[str]] = []
            with file_path.open("r", encoding="utf-8-sig", newline="") as f:
                for row in csv.reader(f):
                    padded = [(c or "").strip() for c in row]
                    while len(padded) < 5:
                        padded.append("")
                    rows.append(padded[:5])
            return [(file_path.stem, rows)]

        if suffix in {".xlsx", ".xlsm"}:
            sheets: list[tuple[str, list[list[str]]]] = []
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            try:
                for sheet in wb.worksheets:
                    sheet_rows: list[list[str]] = []
                    for raw_row in sheet.iter_rows(values_only=True):
                        padded = [
                            str(c).strip() if c is not None else "" for c in raw_row
                        ]
                        while len(padded) < 5:
                            padded.append("")
                        sheet_rows.append(padded[:5])
                    if sheet_rows:
                        sheets.append((sheet.title, sheet_rows))
            finally:
                wb.close()
            return sheets

        raise ValueError(f"Unsupported spreadsheet format: {file_path.suffix}")

    def _select_parser(self, rows: list[list[str]]) -> SpreadsheetParser:
        for parser in self.parsers:
            if parser.can_parse(rows):
                return parser
        raise ValueError(
            "No registered SpreadsheetParser matched the worksheet layout."
        )

    def load(
        self,
        file_path: Path,
        metadata: Metadata,
        only_subsets: list[str] | None = None,
    ) -> dict[str, Any]:
        sheets = self._read_sheets(file_path)
        all_subsets: list[SubsetInfo] = []
        all_cards: list[Card] = []

        for sheet_title, rows in sheets:
            if not any(any(r) for r in rows):
                continue
            parser = self._select_parser(rows)
            print(
                f"[SpreadsheetLoader] Sheet '{sheet_title}' -> strategy={parser.name}",
                flush=True,
            )
            subsets, cards = parser.parse(
                rows, metadata, only_subsets=only_subsets
            )
            all_subsets.extend(subsets)
            all_cards.extend(cards)

        return UnifiedChecklist(
            metadata=metadata,
            subsets=all_subsets,
            cards=all_cards,
        ).to_dict()

