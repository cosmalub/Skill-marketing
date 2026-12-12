#!/usr/bin/env python3
"""
Создаёт локальный xlsx-файл для пары Ниша-Гео с двумя пустыми листами + заголовками.

Использование:
    python3 _init_competitors_xlsx.py <Niche> <Geo>

Пример:
    python3 _init_competitors_xlsx.py jewelry UA
    → niches/jewelry-UA/jewelry-UA-competitors.xlsx

Если файл уже существует — не перезаписывает, печатает сообщение и выходит с code 0.
"""
import sys
import os
from openpyxl import Workbook

if len(sys.argv) != 3:
    print("Usage: python3 _init_competitors_xlsx.py <Niche> <Geo>", file=sys.stderr)
    sys.exit(1)

NICHE, GEO = sys.argv[1], sys.argv[2]
out_dir = f"niches/{NICHE}-{GEO}"
os.makedirs(out_dir, exist_ok=True)
out_path = f"{out_dir}/{NICHE}-{GEO}-competitors.xlsx"

if os.path.exists(out_path):
    print(f"already exists: {out_path}")
    sys.exit(0)

wb = Workbook()

# Лист 1: Google
ws_g = wb.active
ws_g.title = f"{NICHE}-{GEO}-Google"
ws_g.append([
    "Website (URL)",
    "Компания",
    "advertiserId",
    "ads_count",
    "first_seen",
    "last_seen",
    "approxDaysShownMax",
    "adFormats",
    "Google AdsTransparency link",
])

# Лист 2: Meta
ws_m = wb.create_sheet(f"{NICHE}-{GEO}-Meta")
ws_m.append([
    "Meta page name",
    "Meta page URL",
    "Meta Ads Library link",
    "Meta Ads Landing Page",
    "pageCategories",
    "pageLikeCount",
    "platforms",
    "isActive",
    "startDate",
])

wb.save(out_path)
print(f"created: {out_path}")
print(f"  Sheets: {[s.title for s in wb.worksheets]}")
