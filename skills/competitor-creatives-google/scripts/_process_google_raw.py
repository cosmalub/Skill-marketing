#!/usr/bin/env python3
"""
Объединяет raw-выдачу solidcode/ads-transparency-scraper по нескольким доменам в
единый Google-RawData.xlsx и google-input.json для последующего маппинга.

Применяет ОБЯЗАТЕЛЬНЫЙ fix: swap adFormat text↔image (solidcode возвращает их перевёрнутыми).

Использование:
    python3 _process_google_raw.py <Niche> <Geo> <raw_json_paths.json>

raw_json_paths.json — список dict'ов вида:
    [
      {"domain": "example.com", "advertiserName": null, "items_file": "/path/to/items.json"},
      {"domain": "other.io", "advertiserName": null, "items_file": "/path/to/items.json"},
      ...
    ]

Каждый items_file — массив dict'ов как возвращает get-dataset-items для solidcode.

Output:
    niches/{Niche}-{Geo}/Google-RawData.xlsx — полная выдача со swap'ом и маппингом domain
    niches/{Niche}-{Geo}/google-input.json — карта website → company для Блока 3
"""
import sys
import os
import json
from openpyxl import Workbook
from collections import Counter

if len(sys.argv) != 4:
    print("Usage: python3 _process_google_raw.py <Niche> <Geo> <raw_json_paths.json>", file=sys.stderr)
    sys.exit(1)

NICHE, GEO, PATHS_FILE = sys.argv[1], sys.argv[2], sys.argv[3]
out_dir = f"niches/{NICHE}-{GEO}"
os.makedirs(out_dir, exist_ok=True)

# --- swap text↔image (production-fix, solidcode возвращает перевёрнутыми) ---
def swap_ad_format(fmt):
    if fmt == "text": return "image"
    if fmt == "image": return "text"
    return fmt

# --- Load all raw items ---
paths_meta = json.load(open(PATHS_FILE))
all_rows = []
input_map = {}  # website → company

for entry in paths_meta:
    domain = entry["domain"]
    company_hint = entry.get("advertiserName")
    items_file = entry["items_file"]
    if not os.path.exists(items_file):
        print(f"WARN: missing {items_file}, skipping", file=sys.stderr)
        continue
    items = json.load(open(items_file))
    if isinstance(items, dict) and "items" in items:
        items = items["items"]
    for item in items:
        if not item:
            continue
        row = {
            "Website (URL)": domain,
            "Company": item.get("advertiserName") or company_hint or "",
            "advertiserId": item.get("advertiserId") or "",
            "creativeId": item.get("creativeId") or "",
            "adFormat": swap_ad_format(item.get("adFormat")),
            "firstShown": item.get("firstShown") or "",
            "lastShown": item.get("lastShown") or "",
            "approxDaysShown": item.get("approxDaysShown") or "",
            "adUrl": item.get("adUrl") or "",
            "platform": item.get("platform") or "",
            "region": item.get("region") or GEO,
        }
        all_rows.append(row)
        # input_map: один domain → company (preferred non-empty)
        if domain not in input_map and row["Company"]:
            input_map[domain] = row["Company"]

# --- Dedup by creativeId ---
seen_creatives = set()
deduped = []
for r in all_rows:
    cid = r["creativeId"]
    if cid in seen_creatives:
        continue
    seen_creatives.add(cid)
    deduped.append(r)

# --- Write Google-RawData.xlsx ---
xlsx_path = f"{out_dir}/Google-RawData.xlsx"
wb = Workbook()
ws = wb.active
ws.title = "Google-RawData"
headers = ["Website (URL)", "Company", "advertiserId", "creativeId", "adFormat",
           "firstShown", "lastShown", "approxDaysShown", "adUrl", "platform", "region"]
ws.append(headers)
for r in deduped:
    ws.append([r[h] for h in headers])
wb.save(xlsx_path)

# --- Write google-input.json (for Block 3 mapping) ---
input_json_path = f"{out_dir}/google-input.json"
json.dump([{"website": w, "company": c} for w, c in input_map.items()],
          open(input_json_path, "w"), ensure_ascii=False, indent=2)

# --- Summary ---
fmt_counts = Counter(r["adFormat"] for r in deduped)
print(f"========== Google Block 2.1 SUMMARY ==========")
print(f"Total raw rows:    {len(all_rows)}")
print(f"After dedup:       {len(deduped)}")
print(f"Unique advertisers:{len({r['advertiserId'] for r in deduped if r['advertiserId']})}")
print(f"Unique websites:   {len({r['Website (URL)'] for r in deduped})}")
print(f"Format distribution:")
for fmt, cnt in fmt_counts.most_common():
    print(f"  {fmt}: {cnt}")
print(f"\nSaved: {xlsx_path}")
print(f"Saved: {input_json_path}")
