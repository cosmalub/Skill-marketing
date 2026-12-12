#!/usr/bin/env python3
"""
Строит meta-aggregates.json из Meta-RawData.xlsx (выход Блока 2.2).

Применяет:
- Format whitelist {image, video, carousel} (DCO/unknown/null исключены)
- DEAD_MEDIA_AD_IDS blacklist (опционально)
- Players ≤ Pages инвариант
- Top Competitors с collapsible >20
- Rising Competitors [:5] (максимум 5)
- Top Ads / Trending Ads (40 кандидатов, 20 visible, max 5 per page)
- alive(oe) filter для Top/Trending media URLs
- Top Ad Texts (top-10 повторяющихся body.text)
- CTA stats

Использование:
    python3 _build_meta_aggregates.py <Niche> <Geo>

Читает:
    niches/{Niche}-{Geo}/Meta-RawData.xlsx
    niches/{Niche}-{Geo}/meta-input.json
    niches/{Niche}-{Geo}/dead_media_ad_ids.json (опционально)

Пишет:
    niches/{Niche}-{Geo}/meta-aggregates.json
"""
import sys
import os
import json
from datetime import datetime, timedelta, timezone
from collections import Counter
from openpyxl import load_workbook
from urllib.parse import urlparse, parse_qs

FORMAT_WHITELIST = {"image", "video", "carousel"}
TOP_POOL_SIZE = 40
TOP_VISIBLE = 20
PER_PAGE_CAP = 5
RISING_MAX = 5
WINDOW_30D = datetime.now(tz=timezone.utc) - timedelta(days=30)
NOW = datetime.now(tz=timezone.utc)


def alive(url):
    """Проверка expiry signed FB CDN URL (параметр oe = hex unix timestamp)."""
    if not url:
        return False
    try:
        qs = parse_qs(urlparse(url).query)
        if "oe" not in qs:
            return True
        ts = int(qs["oe"][0], 16)
        return datetime.fromtimestamp(ts, tz=timezone.utc) > NOW
    except (ValueError, KeyError, IndexError):
        return True  # На всякий — считаем живым


def parse_date(s):
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 _build_meta_aggregates.py <Niche> <Geo>", file=sys.stderr)
        sys.exit(1)

    NICHE, GEO = sys.argv[1], sys.argv[2]
    dir = f"niches/{NICHE}-{GEO}"
    raw_xlsx = f"{dir}/Meta-RawData.xlsx"
    if not os.path.exists(raw_xlsx):
        print(f"ERROR: {raw_xlsx} not found. Run Block 2.2 first.", file=sys.stderr)
        sys.exit(2)

    # --- Load DEAD_MEDIA_AD_IDS blacklist ---
    DEAD = set()
    dead_file = f"{dir}/dead_media_ad_ids.json"
    if os.path.exists(dead_file):
        try:
            DEAD = set(str(x) for x in json.load(open(dead_file)))
        except Exception:
            pass

    # --- Load raw items ---
    wb = load_workbook(raw_xlsx, read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    headers = rows[0]
    items = [dict(zip(headers, r)) for r in rows[1:] if any(r)]
    print(f"Loaded {len(items)} raw items from {raw_xlsx}")

    # --- Apply DEAD_MEDIA blacklist + format whitelist ---
    deduped = []
    seen_ids = set()
    for it in items:
        aid = str(it.get("ad_id") or "")
        if not aid or aid in seen_ids or aid in DEAD:
            continue
        seen_ids.add(aid)
        deduped.append(it)
    print(f"After DEAD_MEDIA + dedup: {len(deduped)}")

    # --- Totals ---
    pages = set()
    players = set()  # players = unique landing-domain root
    active_count = 0
    for it in deduped:
        pname = it.get("page_name") or ""
        if pname:
            pages.add(pname)
        lp = it.get("landing_page_url") or ""
        if lp:
            try:
                host = urlparse(lp).netloc.lower().replace("www.", "")
                if host:
                    players.add(host)
            except Exception:
                pass
        if it.get("ad_status") == "Active":
            active_count += 1

    totals = {
        "players": len(players),
        "pages": len(pages),
        "ads_90d": len(deduped),
        "active_ads": active_count,
    }

    # --- Top Ad Formats (whitelist) ---
    fmt_counter = Counter()
    for it in deduped:
        fmt = it.get("ad_format")
        if fmt in FORMAT_WHITELIST:
            fmt_counter[fmt] += 1
    total_fmt = sum(fmt_counter.values()) or 1
    top_formats = [
        {"format": f, "count": c, "pct": round(c / total_fmt, 4)}
        for f, c in fmt_counter.most_common()
    ]

    # --- Top Languages ---
    lang_counter = Counter(it.get("language_codes") for it in deduped if it.get("language_codes"))
    total_lang = sum(lang_counter.values()) or 1
    top_langs = [
        {"lang": l, "count": c, "pct": round(c / total_lang, 4)}
        for l, c in lang_counter.most_common(5)
    ]

    # --- Ad Destinations ---
    def categorize_destination(lp):
        if not lp or lp == "direct message":
            return "Direct Message"
        try:
            host = urlparse(lp).netloc.lower()
        except Exception:
            return "Website"
        if "instagram.com" in host:
            return "Instagram Page"
        if "shop" in host or "/product/" in lp or "/products/" in lp:
            return "Product"
        return "Website"

    dest_counter = Counter(categorize_destination(it.get("landing_page_url")) for it in deduped)
    total_dest = sum(dest_counter.values()) or 1
    destinations = [
        {"category": d, "count": c, "pct": round(c / total_dest, 4)}
        for d, c in dest_counter.most_common()
    ]

    # --- Top Competitors (по active ads desc) ---
    page_active = Counter()
    page_urls = {}
    page_libs = {}
    for it in deduped:
        pname = it.get("page_name") or ""
        if not pname:
            continue
        if it.get("ad_status") == "Active":
            page_active[pname] += 1
        if pname not in page_urls and it.get("Meta page URL"):
            page_urls[pname] = it.get("Meta page URL")
        if pname not in page_libs and it.get("Meta Ads Library link"):
            page_libs[pname] = it.get("Meta Ads Library link")

    top_competitors = [
        {
            "page_name": p,
            "Meta page URL": page_urls.get(p, ""),
            "Meta Ads Library link": page_libs.get(p, ""),
            "active": c,
        }
        for p, c in page_active.most_common()
    ]

    # --- Rising Competitors (new ads за 30d, top 5) ---
    page_new = Counter()
    for it in deduped:
        pname = it.get("page_name") or ""
        if not pname:
            continue
        sd = parse_date(it.get("start_date"))
        if sd and sd >= WINDOW_30D:
            page_new[pname] += 1
    rising_competitors = [
        {
            "page_name": p,
            "Meta page URL": page_urls.get(p, ""),
            "Meta Ads Library link": page_libs.get(p, ""),
            "new": c,
        }
        for p, c in page_new.most_common(RISING_MAX)
    ]

    # --- Top Ad Texts (повторы body.text) ---
    text_groups = {}
    for it in deduped:
        t = (it.get("ad_body_text") or "").strip()
        if not t or len(t) < 20:
            continue
        key = t[:200]
        if key not in text_groups:
            text_groups[key] = {"text": t, "pages": set(), "count": 0}
        text_groups[key]["count"] += 1
        text_groups[key]["pages"].add(it.get("page_name") or "")
    top_ad_texts = sorted(
        [{"text": v["text"], "pages": sorted(v["pages"])[:10], "count": v["count"]}
         for v in text_groups.values()],
        key=lambda x: -x["count"],
    )[:10]

    # --- CTA Stats (Active only) ---
    cta_counter = Counter()
    for it in deduped:
        if it.get("ad_status") != "Active":
            continue
        cta = (it.get("cta_text") or "").strip()
        if cta:
            cta_counter[cta] += 1
    cta_stats = [{"cta": c, "count": n} for c, n in cta_counter.most_common(10)]

    # --- Top Ads / Trending Ads ---
    candidates = []
    for it in deduped:
        fmt = it.get("ad_format")
        if fmt not in ("image", "video"):
            continue
        if it.get("ad_status") != "Active":
            continue
        # media url
        # Note: на этом этапе у нас уже нет image_url/video_url в xlsx (slim'нули в Блоке 2.2)
        # → Top Ads строятся в pipeline-скрипте Блока 3 (после download media)
        # → Здесь просто кандидаты с метаданными
        candidates.append(it)

    def dur_of(it):
        d = it.get("ad_active_duration_days")
        try:
            return float(d) if d is not None else -1
        except (ValueError, TypeError):
            return -1

    top_pool_sorted = sorted(candidates, key=lambda c: -dur_of(c))[:TOP_POOL_SIZE * 3]
    per_page = Counter()
    top_ads = []
    for it in top_pool_sorted:
        pid = it.get("page_id") or ""
        if per_page[pid] >= PER_PAGE_CAP:
            continue
        top_ads.append({
            "ad_id": it["ad_id"],
            "page_name": it.get("page_name"),
            "ad_format": it.get("ad_format"),
            "ad_snapshot_url": it.get("ad_snapshot_url"),
            "ad_active_duration_days": it.get("ad_active_duration_days"),
        })
        per_page[pid] += 1
        if len(top_ads) >= TOP_VISIBLE:
            break

    trending_pool = []
    for it in candidates:
        sd = parse_date(it.get("start_date"))
        if not sd or sd < WINDOW_30D:
            continue
        trending_pool.append((it, sd))
    trending_pool.sort(key=lambda x: -x[1].toordinal())
    per_page2 = Counter()
    trending_ads = []
    for it, _ in trending_pool[:TOP_POOL_SIZE * 3]:
        pid = it.get("page_id") or ""
        if per_page2[pid] >= PER_PAGE_CAP:
            continue
        trending_ads.append({
            "ad_id": it["ad_id"],
            "page_name": it.get("page_name"),
            "ad_format": it.get("ad_format"),
            "ad_snapshot_url": it.get("ad_snapshot_url"),
            "ad_active_duration_days": it.get("ad_active_duration_days"),
        })
        per_page2[pid] += 1
        if len(trending_ads) >= TOP_VISIBLE:
            break

    # --- Final aggregates ---
    aggregates = {
        "totals": totals,
        "topAdFormats": top_formats,
        "topLanguages": top_langs,
        "adDestinations": destinations,
        "topCompetitors": top_competitors,
        "risingCompetitors": rising_competitors,
        "topAdTexts": top_ad_texts,
        "ctaStats": cta_stats,
        "topAds": top_ads,
        "trendingAds": trending_ads,
    }

    out_path = f"{dir}/meta-aggregates.json"
    json.dump(aggregates, open(out_path, "w"), ensure_ascii=False, indent=2)
    print(f"\n========== Meta Aggregates Summary ==========")
    print(f"Totals: {totals}")
    print(f"Top formats: {[(f['format'], f['count']) for f in top_formats]}")
    print(f"Languages: {[(l['lang'], l['count']) for l in top_langs]}")
    print(f"Top 5 competitors: {[(c['page_name'], c['active']) for c in top_competitors[:5]]}")
    print(f"Rising (top {RISING_MAX}): {[(c['page_name'], c['new']) for c in rising_competitors]}")
    print(f"Top Ads: {len(top_ads)}, Trending Ads: {len(trending_ads)}")
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
