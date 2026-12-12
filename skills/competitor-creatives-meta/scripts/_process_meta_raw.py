#!/usr/bin/env python3
"""
Объединяет raw-выдачу apify/facebook-ads-scraper из нескольких параллельных батчей,
применяет адаптер schema, делает multi-key page mapping к meta-input.json,
дедуплицирует по ad_id, опционально применяет DEAD_MEDIA_AD_IDS blacklist,
и сохраняет Meta-RawData.xlsx + meta-input.json.

Использование:
    python3 _process_meta_raw.py <Niche> <Geo> <raw_batches.json> [--dead-media DEAD_IDS.json]

raw_batches.json — список dict'ов с raw-выдачей:
    [
      {"batch": 1, "items_file": "/path/to/batch1.json"},
      {"batch": 2, "items_file": "/path/to/batch2_part1.json"},
      ...
    ]

Output:
    niches/{Niche}-{Geo}/Meta-RawData.xlsx — полная адаптированная выдача с маппингом
    niches/{Niche}-{Geo}/meta-input.json — карта pages для Блока 3
"""
import sys
import os
import json
import re
from openpyxl import Workbook
from collections import Counter

# Импорт адаптера из той же папки
sys.path.insert(0, os.path.dirname(__file__))
from _apify_adapter import adapt_item, adapt_apify


def normalize_quotes(s):
    """Curly quotes → straight (для надёжного сравнения)."""
    if not s:
        return ""
    return str(s).replace('"', '"').replace('"', '"').replace("'", "'").replace("'", "'")


def extract_uid_from_url(url):
    """Извлекает numeric UID из Meta page URL вида https://facebook.com/100083840817532/"""
    if not url:
        return None
    m = re.search(r"facebook\.com/(\d{6,})/?", url)
    return m.group(1) if m else None


def extract_slug_from_url(url):
    """Извлекает URL slug из https://facebook.com/Kolomatsky.gemstones/"""
    if not url:
        return None
    m = re.search(r"facebook\.com/([A-Za-z0-9_.-]+)/?", url)
    if m and not m.group(1).isdigit():
        return m.group(1)
    return None


def build_page_lookup(competitors_xlsx, niche, geo):
    """
    Читает meta-лист competitor-xlsx из Блока 1, строит lookup для маппинга
    raw items к нашим Meta page URL.
    """
    from openpyxl import load_workbook
    wb = load_workbook(competitors_xlsx, read_only=True)
    sheet_name = f"{niche}-{geo}-Meta"
    if sheet_name not in wb.sheetnames:
        print(f"WARN: sheet {sheet_name} not found in {competitors_xlsx}", file=sys.stderr)
        return {}, []
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {}, []
    headers = rows[0]
    records = [dict(zip(headers, r)) for r in rows[1:] if any(r)]

    # Multi-key lookup
    lookup_by_page_id = {}
    lookup_by_uid = {}
    lookup_by_slug = {}
    lookup_by_name = {}
    for rec in records:
        page_url = rec.get("Meta page URL") or ""
        page_name = rec.get("Meta page name") or ""
        ads_lib_link = rec.get("Meta Ads Library link") or ""
        landing = rec.get("Meta Ads Landing Page") or ""
        # Извлеки page_id из ads-lib-link если есть
        page_id_from_link = None
        m = re.search(r"view_all_page_id=(\d+)", ads_lib_link)
        if m:
            page_id_from_link = m.group(1)

        entry = {
            "Meta page name": page_name,
            "Meta page URL": page_url,
            "Meta Ads Library link": ads_lib_link,
            "Meta Ads Landing Page": landing,
        }

        # Key 1: page_id from ads-lib-link
        if page_id_from_link:
            lookup_by_page_id[page_id_from_link] = entry
        # Key 2: numeric UID from page URL
        uid = extract_uid_from_url(page_url)
        if uid:
            lookup_by_uid[uid] = entry
        # Key 3: URL slug
        slug = extract_slug_from_url(page_url)
        if slug:
            lookup_by_slug[slug.lower()] = entry
        # Key 4: lower-case page name
        if page_name:
            lookup_by_name[normalize_quotes(page_name).lower().strip()] = entry

    return {
        "by_page_id": lookup_by_page_id,
        "by_uid": lookup_by_uid,
        "by_slug": lookup_by_slug,
        "by_name": lookup_by_name,
    }, records


def match_to_input(adapted_row, lookup):
    """4-ключевая стратегия маппинга raw → meta-input."""
    pid = adapted_row.get("page_id", "")
    pname = adapted_row.get("page_name", "")

    # Key 1: page_id точное совпадение
    if pid and pid in lookup["by_page_id"]:
        return lookup["by_page_id"][pid]
    # Key 2: numeric UID
    if pid and pid in lookup["by_uid"]:
        return lookup["by_uid"][pid]
    # Key 3: URL slug (page_id может быть slug)
    if pid and pid.lower() in lookup["by_slug"]:
        return lookup["by_slug"][pid.lower()]
    # Key 4: lower-case page name
    if pname:
        key = normalize_quotes(pname).lower().strip()
        if key in lookup["by_name"]:
            return lookup["by_name"][key]
    return None


def main():
    if len(sys.argv) < 4:
        print("Usage: python3 _process_meta_raw.py <Niche> <Geo> <raw_batches.json> [--dead-media DEAD_IDS.json]",
              file=sys.stderr)
        sys.exit(1)

    NICHE, GEO, BATCHES_FILE = sys.argv[1], sys.argv[2], sys.argv[3]
    dead_media_file = None
    if "--dead-media" in sys.argv:
        i = sys.argv.index("--dead-media")
        if i + 1 < len(sys.argv):
            dead_media_file = sys.argv[i + 1]

    out_dir = f"niches/{NICHE}-{GEO}"
    os.makedirs(out_dir, exist_ok=True)
    competitors_xlsx = f"{out_dir}/{NICHE}-{GEO}-competitors.xlsx"
    if not os.path.exists(competitors_xlsx):
        print(f"ERROR: missing {competitors_xlsx}. Run Block 1 first.", file=sys.stderr)
        sys.exit(2)

    # --- DEAD_MEDIA_AD_IDS blacklist (опционально) ---
    DEAD_MEDIA = set()
    if dead_media_file and os.path.exists(dead_media_file):
        try:
            DEAD_MEDIA = set(str(x) for x in json.load(open(dead_media_file)))
            print(f"Loaded DEAD_MEDIA_AD_IDS blacklist: {len(DEAD_MEDIA)} ad_id'ов")
        except Exception as e:
            print(f"WARN: failed to load DEAD_MEDIA: {e}", file=sys.stderr)

    # --- Build page lookup из competitors-xlsx ---
    lookup, input_records = build_page_lookup(competitors_xlsx, NICHE, GEO)

    # --- Load all batches ---
    batches_meta = json.load(open(BATCHES_FILE))
    raw_count_before = 0
    deduped = []
    seen_ids = set()
    unmapped_pages = Counter()
    per_batch_counts = {}

    for batch_entry in batches_meta:
        batch_id = batch_entry.get("batch", "?")
        items_file = batch_entry["items_file"]
        if not os.path.exists(items_file):
            print(f"WARN: missing {items_file}, skipping batch {batch_id}", file=sys.stderr)
            continue
        raw = json.load(open(items_file))
        if isinstance(raw, dict) and "items" in raw:
            raw = raw["items"]
        per_batch_counts[batch_id] = len(raw)
        raw_count_before += len(raw)

        for it in raw:
            if not it:
                continue
            adapted = adapt_item(it)
            if not adapted:
                continue
            # Blacklist check
            if adapted["ad_id"] in DEAD_MEDIA:
                continue
            # Dedup by ad_id
            if adapted["ad_id"] in seen_ids:
                continue
            seen_ids.add(adapted["ad_id"])
            # Map to meta-input
            mapped = match_to_input(adapted, lookup)
            if mapped:
                adapted["Meta page URL"] = mapped["Meta page URL"]
                adapted["Meta Ads Library link"] = mapped["Meta Ads Library link"]
                adapted["Meta Ads Landing Page"] = mapped["Meta Ads Landing Page"]
            else:
                adapted["Meta page URL"] = ""
                adapted["Meta Ads Library link"] = ""
                adapted["Meta Ads Landing Page"] = ""
                unmapped_pages[adapted.get("page_id", "")] += 1
            deduped.append(adapted)

    # --- Write Meta-RawData.xlsx ---
    xlsx_path = f"{out_dir}/Meta-RawData.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Meta-RawData"
    headers = [
        "page_name", "Meta page URL", "Meta Ads Landing Page", "page_id",
        "ad_id", "ad_format", "ad_status", "ad_body_text", "ad_headline",
        "cta_text", "landing_page_url", "ad_snapshot_url",
        "start_date", "end_date", "ad_active_duration_days",
        "publisher_platforms", "language_codes",
    ]
    ws.append(headers)
    for r in deduped:
        ws.append([r.get(h) for h in headers])
    wb.save(xlsx_path)

    # --- Write meta-input.json (карта pages для Блока 3) ---
    input_json_path = f"{out_dir}/meta-input.json"
    json.dump(input_records, open(input_json_path, "w"), ensure_ascii=False, indent=2)

    # --- Summary ---
    fmt_counts = Counter(r["ad_format"] for r in deduped)
    status_counts = Counter(r["ad_status"] for r in deduped)
    print(f"========== Meta Block 2.2 SUMMARY ==========")
    print(f"Per-batch raw counts: {per_batch_counts}")
    print(f"Total raw before dedup: {raw_count_before}")
    print(f"After dedup + blacklist: {len(deduped)}")
    print(f"Unmapped page_ids (not in meta-input): {len(unmapped_pages)}")
    if unmapped_pages:
        print(f"  Top unmapped: {unmapped_pages.most_common(5)}")
    print(f"Format distribution: {dict(fmt_counts)}")
    print(f"Status: {dict(status_counts)}")
    print(f"\nSaved: {xlsx_path}")
    print(f"Saved: {input_json_path}")


if __name__ == "__main__":
    main()
