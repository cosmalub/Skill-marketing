#!/usr/bin/env python3
"""
Удаляет строки из локального xlsx по списку match-значений (websites или page names).

Универсальный helper для cleanup-widget'а: пользователь отметил чекбоксами какие
строки удалить, и этот скрипт получает финальный список match-значений.

Использование:
    python3 _remove_rows.py <Niche> <Geo> <channel> <match_values_json>

    channel: "Google" или "Meta"
    match_values_json: JSON-массив строк

Примеры:
    python3 _remove_rows.py jewelry UA Google '["example.com", "agency.io"]'
    python3 _remove_rows.py jewelry UA Meta '["Marketplace Page", "Off-topic Brand"]'

Логика:
- Для Google — match по колонке "Website (URL)" (case-insensitive)
- Для Meta — match по колонке "Meta page name" (case-insensitive, normalized quotes)

После удаления:
- Сохраняет xlsx
- Добавляет удалённые строки в .md в раздел "Нецелевые сайты"/"Нецелевые Meta-страницы"
  для подгрузки при следующих прогонах
- Печатает summary
"""
import sys
import os
import json
from openpyxl import load_workbook
from datetime import datetime


def normalize_str(s):
    if not s:
        return ""
    s = str(s).strip().lower()
    # Normalize quotes
    s = s.replace('"', '"').replace('"', '"').replace("'", "'").replace("'", "'")
    return s


def main():
    if len(sys.argv) != 5:
        print("Usage: python3 _remove_rows.py <Niche> <Geo> <channel> <match_values_json>", file=sys.stderr)
        sys.exit(1)

    NICHE, GEO, CHANNEL = sys.argv[1], sys.argv[2], sys.argv[3]
    if CHANNEL not in ("Google", "Meta"):
        print(f"ERROR: channel must be 'Google' or 'Meta', got '{CHANNEL}'", file=sys.stderr)
        sys.exit(2)

    try:
        match_values = json.loads(sys.argv[4])
        if not isinstance(match_values, list):
            raise ValueError("match_values_json must be a JSON array")
    except (json.JSONDecodeError, ValueError) as e:
        print(f"ERROR: invalid match_values_json: {e}", file=sys.stderr)
        sys.exit(2)

    if not match_values:
        print("INFO: empty match_values — nothing to remove")
        sys.exit(0)

    nd = f"niches/{NICHE}-{GEO}"
    xlsx_path = f"{nd}/{NICHE}-{GEO}-competitors.xlsx"
    md_path = f"{nd}/{NICHE}-{GEO}.md"
    if not os.path.exists(xlsx_path):
        print(f"ERROR: {xlsx_path} not found", file=sys.stderr)
        sys.exit(2)

    sheet_name = f"{NICHE}-{GEO}-{CHANNEL}"
    match_col = "Website (URL)" if CHANNEL == "Google" else "Meta page name"

    wb = load_workbook(xlsx_path)
    if sheet_name not in wb.sheetnames:
        print(f"ERROR: sheet {sheet_name} not found in {xlsx_path}", file=sys.stderr)
        sys.exit(2)
    ws = wb[sheet_name]

    rows = list(ws.iter_rows(values_only=False))  # keep cells for delete
    if len(rows) < 2:
        print(f"INFO: sheet {sheet_name} is empty, nothing to remove")
        sys.exit(0)

    headers = [c.value for c in rows[0]]
    if match_col not in headers:
        print(f"ERROR: column '{match_col}' not found in {sheet_name}", file=sys.stderr)
        sys.exit(2)
    match_idx = headers.index(match_col)

    # Normalize match values for case-insensitive comparison
    match_set = {normalize_str(v) for v in match_values}

    # Find rows to delete (collect their xlsx row indices)
    rows_to_delete = []
    removed_records = []
    for idx, row in enumerate(rows[1:], start=2):  # start=2 because openpyxl is 1-indexed and we skip header
        cell_val = row[match_idx].value
        if normalize_str(cell_val) in match_set:
            rows_to_delete.append(idx)
            removed_records.append({
                "match_value": cell_val,
                "all_cells": [c.value for c in row],
            })

    # Delete rows in reverse order to preserve indices
    for idx in reversed(rows_to_delete):
        ws.delete_rows(idx)

    wb.save(xlsx_path)

    # Append to .md raздел нецелевых
    section_header = "## Нецелевые сайты (помечено пользователем)" if CHANNEL == "Google" else "## Нецелевые Meta-страницы (помечено пользователем)"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    if os.path.exists(md_path):
        md_content = open(md_path, encoding='utf-8').read()
    else:
        md_content = f"# {NICHE}-{GEO} Competitor Research\n\n"
        section_header_new = section_header + "\n"

    if section_header in md_content:
        # Add new entries under existing section
        new_entries = "\n".join(f"- `{r['match_value']}` (removed {timestamp})" for r in removed_records)
        # Insert after the section header line
        idx = md_content.find(section_header)
        line_end = md_content.find("\n", idx)
        md_content = md_content[:line_end + 1] + new_entries + "\n" + md_content[line_end + 1:]
    else:
        # Add section at the end
        md_content += f"\n\n{section_header}\n\n"
        md_content += "\n".join(f"- `{r['match_value']}` (removed {timestamp})" for r in removed_records)
        md_content += "\n"

    with open(md_path, "w", encoding='utf-8') as f:
        f.write(md_content)

    # Summary
    print(f"========== Remove Rows Summary ==========")
    print(f"Channel: {CHANNEL}")
    print(f"Sheet: {sheet_name}")
    print(f"Match column: {match_col}")
    print(f"Requested to remove: {len(match_values)}")
    print(f"Actually matched and removed: {len(rows_to_delete)}")
    not_found = match_set - {normalize_str(r['match_value']) for r in removed_records}
    if not_found:
        print(f"Not found (no match): {sorted(not_found)}")
    print(f"Updated: {xlsx_path}")
    print(f"Logged to: {md_path}")


if __name__ == "__main__":
    main()
