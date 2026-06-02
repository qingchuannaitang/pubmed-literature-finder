from __future__ import annotations

import csv
from pathlib import Path
from typing import Union

from pubmed_lit_finder.models import Article


HEADERS = ["PMID", "Title", "Authors", "Journal", "Year", "DOI", "Abstract", "Query", "PubMed Link"]


def export_articles(path: Union[str, Path], articles: list[Article]) -> None:
    output_path = Path(path)
    suffix = output_path.suffix.lower()
    if suffix == ".csv":
        export_csv(output_path, articles)
    elif suffix == ".xlsx":
        export_xlsx(output_path, articles)
    else:
        raise ValueError("仅支持导出 .csv 或 .xlsx 文件。")


def export_csv(path: Path, articles: list[Article]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADERS)
        writer.writeheader()
        for article in articles:
            writer.writerow(article.as_row())


def export_xlsx(path: Path, articles: list[Article]) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
    except ImportError as exc:
        raise RuntimeError("导出 Excel 需要安装 openpyxl。") from exc

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "PubMed Results"
    sheet.append(HEADERS)

    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical="top")

    for article in articles:
        row = article.as_row()
        sheet.append([row[header] for header in HEADERS])

    widths = {
        "A": 14,
        "B": 50,
        "C": 40,
        "D": 32,
        "E": 10,
        "F": 28,
        "G": 70,
        "H": 30,
        "I": 36,
    }
    for column, width in widths.items():
        sheet.column_dimensions[column].width = width

    for row in sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    workbook.save(path)
