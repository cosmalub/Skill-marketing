#!/usr/bin/env python3
"""
Адаптер для apify/facebook-ads-scraper raw items → internal schema.

apify/facebook-ads-scraper отдаёт другую schema чем aiscraperdev (deprecated).
Этот модуль маппит её к нашему внутреннему формату с обязательным DCO format inference.

Ключевые отличия:
- `adArchiveID` → `ad_id`
- `pageName`/`pageId`/`isActive` — на верхнем уровне (не в snapshot)
- `snapshot.displayFormat="DCO"` — Dynamic Creative — инферим формат из media
- `snapshot.images.0.originalImageUrl` / `snapshot.videos.0.videoSdUrl` — флаттенные nested

Использование (как module):
    from _apify_adapter import adapt_item
    adapted = adapt_item(raw_item)
    if adapted: do_something_with(adapted)

Использование (как CLI):
    python3 _apify_adapter.py <raw_items.json> <output_adapted.json>
"""
import sys
import json
import re
from datetime import datetime, timezone


def _flat_or_nested(item, dotted_key):
    """
    Apify иногда даёт flattened ("snapshot.body.text") и иногда nested ("snapshot": {"body": {"text": ...}}).
    Эта функция работает с обоими.
    """
    if dotted_key in item:
        return item[dotted_key]
    parts = dotted_key.split(".")
    val = item
    for p in parts:
        if isinstance(val, dict):
            val = val.get(p)
        elif isinstance(val, list) and p.isdigit():
            try:
                val = val[int(p)]
            except (IndexError, TypeError):
                return None
        else:
            return None
        if val is None:
            return None
    return val


def _detect_language(text):
    """Простой language detection по unicode-ranges. Возвращает ISO-код."""
    if not text:
        return None
    text = str(text)[:200]
    cyrillic = len(re.findall(r"[а-яёА-ЯЁ]", text))
    ukrainian_specific = len(re.findall(r"[іїєґІЇЄҐ]", text))
    if ukrainian_specific > 0:
        return "uk"
    if cyrillic > 5:
        return "ru"
    # Latin script — heuristic для en/de/pl/etc невозможен без проф. библиотек
    if re.search(r"[a-zA-Z]", text):
        return "en"  # default fallback
    return None


def _safe_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def adapt_item(it):
    """
    Адаптирует один raw item из apify/facebook-ads-scraper к internal schema.

    Возвращает dict со стандартными ключами:
        ad_id, page_name, page_id, ad_format, ad_status, ad_body_text, ad_headline,
        cta_text, landing_page_url, ad_snapshot_url, start_date, end_date,
        ad_active_duration_days, publisher_platforms, language_codes,
        image_url, video_url, carousel_cards
    """
    if not it:
        return None

    # --- ad_id (adArchiveID) ---
    ad_id = (
        _flat_or_nested(it, "adArchiveID")
        or _flat_or_nested(it, "adArchiveId")
        or ""
    )
    ad_id = str(ad_id) if ad_id else ""
    if not ad_id:
        return None

    # --- page-level ---
    page_name = _flat_or_nested(it, "pageName") or ""
    page_id = str(_flat_or_nested(it, "pageId") or "")
    is_active = _flat_or_nested(it, "isActive")
    ad_status = "Active" if is_active else "Inactive"

    # --- snapshot fields ---
    display_format = _flat_or_nested(it, "snapshot.displayFormat") or ""
    body_text = _flat_or_nested(it, "snapshot.body.text") or _flat_or_nested(it, "snapshot.bodyText") or ""
    headline = _flat_or_nested(it, "snapshot.title") or ""
    cta = _flat_or_nested(it, "snapshot.ctaText") or ""
    link_url = _flat_or_nested(it, "snapshot.linkUrl") or ""

    # --- media ---
    video_url = (
        _flat_or_nested(it, "snapshot.videos.0.videoSdUrl")
        or _flat_or_nested(it, "snapshot.videos.0.videoHdUrl")
        or _flat_or_nested(it, "snapshot.cards.0.videoSdUrl")
        or ""
    )
    image_url = (
        _flat_or_nested(it, "snapshot.images.0.originalImageUrl")
        or _flat_or_nested(it, "snapshot.cards.0.originalImageUrl")
        or _flat_or_nested(it, "snapshot.images.0.resizedImageUrl")
        or ""
    )

    # carousel cards count
    cards = _flat_or_nested(it, "snapshot.cards") or []
    if not isinstance(cards, list):
        cards = []
    carousel_count = len(cards)

    # --- DCO format inference (production-critical) ---
    # apify возвращает displayFormat="DCO" для Dynamic Creative ads.
    # Это НЕ валидный ad_format для нашего whitelist {image, video, carousel}.
    # Инферим формат из media-presence.
    if display_format == "DCO" or not display_format:
        if video_url:
            ad_format = "video"
        elif carousel_count > 1:
            ad_format = "carousel"
        elif image_url:
            ad_format = "image"
        else:
            ad_format = "unknown"
    else:
        # Normalize standard formats
        df_lower = display_format.lower()
        if "video" in df_lower:
            ad_format = "video"
        elif "carousel" in df_lower:
            ad_format = "carousel"
        elif "image" in df_lower:
            ad_format = "image"
        else:
            ad_format = display_format.lower()

    # --- dates ---
    start_ts = _safe_int(_flat_or_nested(it, "startDate"))
    end_ts = _safe_int(_flat_or_nested(it, "endDate"))

    start_date = None
    end_date = None
    duration_days = None

    if start_ts:
        try:
            start_date = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OSError, OverflowError):
            pass

    if end_ts:
        try:
            end_date = datetime.fromtimestamp(end_ts, tz=timezone.utc).strftime("%Y-%m-%d")
        except (OSError, OverflowError):
            pass

    # ad_active_duration_days
    if start_ts:
        now_ts = end_ts or int(datetime.now(tz=timezone.utc).timestamp())
        duration_days = max(0, (now_ts - start_ts) // 86400)

    # --- publisher platforms ---
    pp = _flat_or_nested(it, "publisherPlatform") or _flat_or_nested(it, "publisherPlatforms") or []
    if isinstance(pp, str):
        pp = [pp]
    if not isinstance(pp, list):
        pp = []
    publisher_platforms = ", ".join(str(p) for p in pp if p)

    # --- ad_snapshot_url (constructed) ---
    ad_snapshot_url = f"https://www.facebook.com/ads/library/?id={ad_id}"

    # --- language detection ---
    lang = _detect_language(body_text) or _detect_language(headline)

    return {
        "ad_id": ad_id,
        "page_name": page_name,
        "page_id": page_id,
        "ad_format": ad_format,
        "ad_status": ad_status,
        "ad_body_text": str(body_text) if body_text else "",
        "ad_headline": str(headline) if headline else "",
        "cta_text": str(cta) if cta else "",
        "landing_page_url": str(link_url) if link_url else "",
        "ad_snapshot_url": ad_snapshot_url,
        "start_date": start_date,
        "end_date": end_date,
        "ad_active_duration_days": duration_days,
        "publisher_platforms": publisher_platforms,
        "language_codes": lang,
        "image_url": image_url,
        "video_url": video_url,
        "carousel_cards_count": carousel_count,
    }


def adapt_apify(items):
    """Адаптирует массив items, отфильтровывает None."""
    return [adapted for it in items if (adapted := adapt_item(it))]


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 _apify_adapter.py <raw_items.json> <output_adapted.json>", file=sys.stderr)
        sys.exit(1)

    raw = json.load(open(sys.argv[1]))
    if isinstance(raw, dict) and "items" in raw:
        raw = raw["items"]
    adapted = adapt_apify(raw)
    json.dump(adapted, open(sys.argv[2], "w"), ensure_ascii=False, indent=2)
    print(f"Adapted {len(raw)} → {len(adapted)} items → {sys.argv[2]}")
