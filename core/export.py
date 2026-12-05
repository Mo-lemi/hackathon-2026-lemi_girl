"""Excel download, laid out like the Reports page: a heading, then one small titled table per
indicator with its "How this is counted" line underneath.

It only ever writes the SUPPRESSED display tables from core/reports.py, so a "<5", "hidden" or
"80% or more" on screen is exactly the same in the file.
"""
import re
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from core.reports import BOTTOM_ROWS, KEY_TEXT

HEADER_FILL = PatternFill("solid", start_color="EDEDED")
GREY = "666666"
WHOLE_NUMBER = re.compile(r"^\d[\d,]*$")  # "1,234"
PERCENT = re.compile(r"^\d+%$")           # "86%"


def _cell_value(text):
    """Screen text -> Excel value: plain numbers and % become real numbers (so Excel can add
    them up or chart them); everything else ("<5", "hidden", "80% or more") stays text."""
    text = str(text)
    if WHOLE_NUMBER.match(text):
        return int(text.replace(",", "")), "#,##0"
    if PERCENT.match(text):
        return int(text[:-1]) / 100, "0%"
    return text, None


def report_to_xlsx(results, title, subtitle):
    """Return the report as .xlsx bytes for st.download_button."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.column_dimensions["A"].width = 38
    for col in "BCDEFGH":
        ws.column_dimensions[col].width = 14

    ws.append([title])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([subtitle])
    ws.append([KEY_TEXT])
    ws["A3"].font = Font(italic=True, color=GREY)
    ws.append([])

    for r in results:
        ws.append([r["section"].upper()])
        ws.cell(ws.max_row, 1).font = Font(size=9, color=GREY)
        ws.append([r["label"]])
        ws.cell(ws.max_row, 1).font = Font(bold=True)

        display = r["display"]
        ws.append([""] + list(display.columns))
        for c in range(1, len(display.columns) + 2):
            cell = ws.cell(ws.max_row, c)
            cell.font = Font(bold=True)
            cell.fill = HEADER_FILL
        for row_name, row in display.iterrows():
            ws.append([row_name])
            line = ws.max_row
            for c, text in enumerate(row, start=2):
                value, fmt = _cell_value(text)
                cell = ws.cell(line, c, value)
                cell.alignment = Alignment(horizontal="right")
                if fmt:
                    cell.number_format = fmt
            if row_name in BOTTOM_ROWS:
                for c in range(1, len(display.columns) + 2):
                    ws.cell(line, c).font = Font(bold=True)

        ws.append([r["how"] + (f" {r['note']}" if r["note"] else "")])
        ws.cell(ws.max_row, 1).font = Font(italic=True, color=GREY)
        ws.append([])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()
