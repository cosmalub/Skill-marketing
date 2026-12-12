#!/usr/bin/env python3
"""
Строит google-aggregates.json из Google-RawData.xlsx (выход Блока 2.1).

Применяет:
- Format whitelist {image, video, text, carousel} (unknown/null исключены)
- Players ≤ Websites инвариант — players = unique website, не advertiserName
- Per-advertiser breakdown в Top Competitors (один website может иметь несколько ad-аккаунтов)
- Top Competitors с collapsible >20
- Rising Competitors [:5]
- Top Media Ads (image format only, 10 visible) — для preview

Использование:
    python3 _build_google_aggregates.py <Niche> <Geo>

Читает:
    niches/{Niche}-{Geo}/Google-RawData.xlsx
    niches/{Niche}-{Geo}/google-input.json

Пишет:
    niches/{Niche}-{Geo}/google-aggregates.json
"""
import sys
import os
import json
from datetime import datetime, timedelta, timezone
from collections import Counter, defaultdict
from openpyxl import load_workbook

FORMAT_WHITELIST = {"image", "video", "text", "carousel"}
TOP_VISIBLE = 20
RISING_MAX = 5
TOP_MEDIA_VISIBLE = 10
WINDOW_30D = datetime.now(tz=timezone.utc) - timedelta(days=30)


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(str(s), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 _build_google_aggregates.py <Niche> <Geo>", file=sys.stderr)
        sys.exit(1)

    NICHE, GEO = sys.argv[1], sys.argv[2]
    dir = f"niches/{NICHE}-{GEO}"
    raw_xlsx = f"{dir}/Google-RawData.xlsx"
    if not os.path.exists(raw_xlsx):
        print(f"ERROR: {raw_xlsx} not found. Run Block 2.1 first.", file=sys.stderr)
        sys.exit(2)

    # --- Load raw items ---
    wb = load_workbook(raw_xlsx, read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = rows[0]
    items = [dict(zip(headers, r)) for r in rows[1:] if any(r)]
    print(f"Loaded {len(items)} Google creatives from {raw_xlsx}")

    # --- Totals ---
    # Players = unique websites (НЕ advertiserName — один бизнес может иметь несколько Google Ads accounts)
    websites = {it.get("Website (URL)") for it in items if it.get("Website (URL)")}
    advertisers = {it.get("advertiserId") for it in items if it.get("advertiserId")}

    # Active = за 60 дней с lastShown
    now = datetime.now(tz=timezone.utc)
    cutoff_60d = now - timedelta(days=60)
    active_ids = set()
    for it in items:
        ls = parse_date(it.get("lastShown"))
        if ls and ls >= cutoff_60d:
            active_ids.add(it.get("creativeId"))

    totals = {
        "players": len(websites),
        "websites": len(websites),
        "advertisers": len(advertisers),
        "ads_30d": len(items),  # total в датасете (за 720d window)
        "active_ads": len(active_ids),
    }

    # --- Top Ad Formats (whitelist) ---
    fmt_counter = Counter()
    for it in items:
        fmt = it.get("adFormat")
        if fmt in FORMAT_WHITELIST:
            fmt_counter[fmt] += 1
    total_fmt = sum(fmt_counter.values()) or 1
    top_formats = [
        {"format": f, "count": c, "pct": round(c / total_fmt, 4)}
        for f, c in fmt_counter.most_common()
    ]

    # --- Top Competitors с per-advertiser breakdown ---
    # Группировка: website → (active_count, [advertisers])
    website_advertisers = defaultdict(lambda: {"active": 0, "advertisers": {}})
    for it in items:
        ws_url = it.get("Website (URL)") or ""
        if not ws_url:
            continue
        cid = it.get("creativeId")
        is_active = cid in active_ids
        if is_active:
            website_advertisers[ws_url]["active"] += 1
        # Track advertisers per website
        aid = it.get("advertiserId") or ""
        aname = it.get("Company") or ""
        if aid:
            if aid not in website_advertisers[ws_url]["advertisers"]:
                website_advertisers[ws_url]["advertisers"][aid] = {
                    "advertiserId": aid,
                    "name": aname,
                    "advertiserLink": f"https://adstransparency.google.com/advertiser/{aid}?region={GEO}",
                }

    top_competitors = []
    for ws_url, data in sorted(website_advertisers.items(), key=lambda x: -x[1]["active"]):
        top_competitors.append({
            "website": ws_url,
            "adsTransparencyLink": f"https://adstransparency.google.com/?region={GEO}&domain={ws_url}",
            "advertisers": list(data["advertisers"].values()),
            "active": data["active"],
        })

    # --- Rising Competitors (new в 30d, top 5) ---
    website_new = Counter()
    for it in items:
        ws_url = it.get("Website (URL)") or ""
        if not ws_url:
            continue
        fs = parse_date(it.get("firstShown"))
        if fs and fs >= WINDOW_30D:
            website_new[ws_url] += 1
    rising_competitors = []
    for ws_url, count in website_new.most_common(RISING_MAX):
        rising_competitors.append({
            "website": ws_url,
            "adsTransparencyLink": f"https://adstransparency.google.com/?region={GEO}&domain={ws_url}",
            "advertisers": list(website_advertisers.get(ws_url, {}).get("advertisers", {}).values()),
            "new": count,
        })

    # --- Top Media Ads (только image, для preview-картинок) ---
    image_items = [it for it in items if it.get("adFormat") == "image" and it.get("creativeId") in active_ids]
    image_items.sort(key=lambda x: -(int(x.get("approxDaysShown") or 0)))
    top_media = [
        {
            "creativeId": it["creativeId"],
            "website": it.get("Website (URL)"),
            "advertiserName": it.get("Company"),
            "adFormat": it.get("adFormat"),
            "adUrl": it.get("adUrl"),
            "approxDaysShown": it.get("approxDaysShown"),
        }
        for it in image_items[:TOP_MEDIA_VISIBLE]
    ]

    # --- Trending Media Ads (свежие, top 10) ---
    image_items_sorted = sorted(
        [it for it in items if it.get("adFormat") == "image"],
        key=lambda x: -(parse_date(x.get("firstShown")) or datetime.min.replace(tzinfo=timezone.utc)).toordinal(),
    )
    trending_media = [
        {
            "creativeId": it["creativeId"],
            "website": it.get("Website (URL)"),
            "advertiserName": it.get("Company"),
            "adFormat": it.get("adFormat"),
            "adUrl": it.get("adUrl"),
        }
        for it in image_items_sorted[:TOP_MEDIA_VISIBLE]
    ]

    aggregates = {
        "totals": totals,
        "topAdFormats": top_formats,
        "topCompetitors": top_competitors,
        "risingCompetitors": rising_competitors,
        "topMediaAds": top_media,
        "trendingMediaAds": trending_media,
    }

    out_path = f"{dir}/google-aggregates.json"
    json.dump(aggregates, open(out_path, "w"), ensure_ascii=False, indent=2)
    print(f"\n========== Google Aggregates Summary ==========")
    print(f"Totals: {totals}")
    print(f"Top formats: {[(f['format'], f['count']) for f in top_formats]}")
    print(f"Top 5 competitors: {[(c['website'], c['active']) for c in top_competitors[:5]]}")
    print(f"Rising (top {RISING_MAX}): {[(c['website'], c['new']) for c in rising_competitors]}")
    print(f"Top Media: {len(top_media)}, Trending Media: {len(trending_media)}")
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
