"""Portable JSON to XLSX export for GitHub users; no proprietary runtime required."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from .paths import project_root


def export_xlsx(records, output: Path, group_field=None):
    if not records:
        raise ValueError('No records; refusing empty delivery workbook')
    keys = list(dict.fromkeys(key for row in records for key in row))
    groups = defaultdict(list)
    for row in records:
        for key, value in row.items():
            if isinstance(value, str) and (len(value) > 32767 or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', value)):
                raise ValueError(f'Excel cannot preserve cell {key}; use lossless JSON/CSV/TXT')
            if value is not None and not isinstance(value, (str, float, int, bool)):
                raise ValueError(f'Nested value in {key}; flatten explicitly before exporting')
        groups[str(row.get(group_field) or 'Unknown') if group_field else 'Data'].append(row)
    wb = Workbook()
    wb.remove(wb.active)
    wb.calculation.calcMode = 'autoNoTable'
    wb.calculation.iterate = True
    wb.calculation.iterateCount = 100
    wb.calculation.iterateDelta = 0.001
    for index, (group, rows) in enumerate(groups.items()):
        name = re.sub(r'[\\/*?:\[\]]', '_', group)[:25]
        if name in wb.sheetnames:
            name += f'_{index}'
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.append(keys)
        for row in rows:
            ws.append([row.get(key) for key in keys])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = 's'  # Untrusted source strings must never become formulas.
                    if cell.value.startswith(('https://', 'http://')) and len(cell.value) < 2048:
                        cell.hyperlink = cell.value
        for row in ws:
            for cell in row:
                cell.font = Font(name='Helvetica Neue', size=10)
                cell.alignment = Alignment(vertical='center', wrap_text=True)
        for cell in ws[1]:
            cell.fill = PatternFill('solid', fgColor='F2F2F2')
            cell.font = Font(name='Helvetica Neue', size=10, bold=True)
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for col, key in enumerate(keys, 1):
            width = 64 if re.search(r'text|description|title|name', key, re.I) else 36
            ws.column_dimensions[get_column_letter(col)].width = width
        ws.row_dimensions[1].height = 32
        for row_number in range(2, ws.max_row + 1):
            # Excel maximum row height is 409 pt. Long bodies remain intact in the formula bar.
            lines = max(1, *(sum(max(1, (len(line) + 55) // 56) for line in str(cell.value or '').splitlines()) for cell in ws[row_number]))
            ws.row_dimensions[row_number].height = min(409, max(28, lines * 14))
        ws.freeze_panes = 'B2'
        table = Table(displayName=f'Delivery{index}', ref=ws.dimensions)
        table.tableStyleInfo = TableStyleInfo(name='TableStyleMedium2', showRowStripes=True)
        ws.add_table(table)
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_title_rows = '1:1'
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.stem + '.tmp.xlsx')
    wb.save(temporary)
    wb.close()
    # Check serialized values, not only an in-memory workbook.
    restored = load_workbook(temporary, read_only=True, data_only=False)
    for ws, rows in zip(restored.worksheets, groups.values(), strict=True):
        expected = [keys, *[[row.get(key) if row.get(key) != '' else None for key in keys] for row in rows]]
        actual = [list(row) for row in ws.iter_rows(values_only=True)]
        if actual != expected:
            restored.close()
            raise ValueError('Saved workbook did not preserve input values')
    restored.close()
    temporary.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--group-field')
    args = parser.parse_args()
    root = project_root()
    args.input = args.input if args.input.is_absolute() else root / args.input
    args.output = args.output if args.output.is_absolute() else root / args.output
    export_xlsx(json.loads(args.input.read_text(encoding='utf-8')), args.output, args.group_field)
    print(args.output)


if __name__ == '__main__':
    main()
