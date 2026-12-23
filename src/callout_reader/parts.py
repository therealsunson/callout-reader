"""The parts list: a CSV file with one row a part, and a column that holds the item numbers."""

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

from .rule import label_of

_ITEM_HEADERS = {
    "item", "itemno", "itemnumber", "items", "no", "number", "ref", "refno", "refnumber", "reference",
    "referenceno", "callout", "calloutno", "key", "keyno", "pos", "posno", "position", "index", "indexno",
    "find", "findno", "findnumber", "balloon", "balloonno", "bubble", "figitem", "#",
}  # fmt: skip
_HEADER_ROWS = 10  # a title or two may stand above the header


class PartsError(ValueError):
    """The file can't be used as a parts list. The message says why, in words for the person who sent it."""


@dataclass
class Row:
    item: str
    """The item number as printed on the drawing, or "" for a row that has none."""
    cells: list[str]


@dataclass
class Parts:
    columns: list[str]
    rows: list[Row]
    item_column: int = 0

    @property
    def items(self) -> list[str]:
        """Every item number once, in the list's order."""
        return list(dict.fromkeys(row.item for row in self.rows if row.item))


def load_parts(path: str | Path) -> Parts:
    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xls", ".xlsm", ".ods", ".numbers"}:
        raise PartsError(f"{path.name} is a workbook. Save it as CSV first (in Excel: File, Save As, CSV UTF-8).")
    table = _table(path.read_bytes())
    if not table:
        raise PartsError(f"{path.name} is empty.")
    head, column = _find_item_column(table)
    if column is None:
        raise PartsError(
            f"{path.name} has no item numbers. It needs a column called Item, Ref, No, Key or Callout, "
            f"or one that holds whole numbers. Its headers are: {', '.join(c or '(blank)' for c in table[head])}."
        )
    body = table[head + 1 :]
    width = max(len(row) for row in table[head:])
    rows = []
    for cells in body:
        cells = cells + [""] * (width - len(cells))
        text = cells[column]
        rows.append(Row(label_of(text) or text.upper(), cells))
    return Parts(table[head] + [""] * (width - len(table[head])), rows, column)


def _table(data: bytes) -> list[list[str]]:
    """The file's rows, each cell trimmed, without the rows that are blank."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # what Excel writes on Windows
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        return []
    split = max(",;\t|", key=lambda mark: sum(line.count(mark) for line in lines[:_HEADER_ROWS]))
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=split)
    return [cells for row in rows if any(cells := [cell.strip() for cell in row])]


def _find_item_column(table: list[list[str]]) -> tuple[int, int | None]:
    """Which row is the header, and which column holds the item numbers."""
    for index, row in enumerate(table[:_HEADER_ROWS]):
        for column, cell in enumerate(row):
            name = re.sub(r"[^a-z]", "", cell.lower()) or cell
            if name in _ITEM_HEADERS and index + 1 < len(table):
                return index, column
    for column in range(max(len(row) for row in table)):
        cells = [row[column] for row in table[1:] if column < len(row) and row[column]]
        if cells and all(label_of(cell) for cell in cells):
            return 0, column
    return 0, None
