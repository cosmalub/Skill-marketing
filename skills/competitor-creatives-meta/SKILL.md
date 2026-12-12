---
name: competitor-creatives-meta
description: "Используй когда пользователь хочет собрать глубокие сырые данные по рекламным креативам конкурентов в Meta Ads Library (Facebook/Instagram) для уже найденной ниши. Триггеры: 'собери Meta креативы для X', 'история Meta/Facebook рекламы [niche]-[geo]', 'все объявления Meta конкурентов', 'Facebook ads scrape', 'creative collection Meta', 'добей креативы Meta для существующей ниши'. Этот скилл читает локальный xlsx из Блока 1, запускает apify/facebook-ads-scraper через call-actor параллельными батчами (7-15 URL на батч), применяет адаптер схемы с DCO inference, делает multi-key page mapping, опционально применяет DEAD_MEDIA_AD_IDS blacklist, и сохраняет в Meta-RawData.xlsx. Стоимость $30-80 на жирной нише (PAY_PER_EVENT $0.005/ad), $5-15 на малой. Запускать ПОСЛЕ Блока 1 и независимо от Google. ВАЖНО: не использует aiscraperdev (deprecated из-за 30-item cap)."
---

# Блок 2.2 — Сбор Meta Ads креативов

Читает локальный xlsx из Блока 1 (список Meta-страниц), запускает `apify/facebook-ads-scraper` параллельными батчами, применяет адаптер схемы с **DCO format inference**, дедуплицирует, маппит к нашему `meta-input.json` через **multi-key strategy**, сохраняет в `Meta-RawData.xlsx`.

**Стоимость:** $30-80 на жирной нише (~87 URL × 100-300 ads/URL × $0.005). На малой (<20 URL): $5-15.
**Время:** ~15-40 мин (3 параллельных батча).

**КРИТИЧНО:** primary actor — `apify/facebook-ads-scraper`, не `aiscraperdev` (тот capитcя на ~30 items/URL — занижает данные в 3-10× раз). См. `references/agents-rules.md` секция 1.

Все ответы пользователю — **на русском**. Production-инциденты — `references/agents-rules.md`.

**⚡ Принцип max автоматизации (MCP → Chrome → User)** — см. `agents-rules.md` секция 7. Для inspect конкретного Meta ad или page (если apify schema поменялся / нужно подсмотреть детали) используй `mcp__Claude_in_Chrome__navigate(url="https://www.facebook.com/ads/library/?id={ad_id}")` + `read_page`, не проси user'а смотреть руками.

**🎛 UI для вопросов** — все confirmation gates и выборы через `AskUserQuestion`. Особенно cost preview на Meta (Block 2.2 — самый дорогой шаг, $30-80) — обязательно структурированный gate с опциями [Полный] [Dry-run] [Меньший батч] [Отмена]. См. `agents-rules.md` секция 9 и шаг 1.1 ниже.

---

## Что на входе

- `Niche`, `Geo` — параметры пары
- Существующий локальный xlsx `niches/{Niche}-{Geo}/{Niche}-{Geo}-competitors.xlsx` с заполненным листом `{Niche}-{Geo}-Meta` из Блока 1

Если xlsx нет — попроси пользователя сначала запустить `competitor-research-block1`.

---

## Шаг 0. Чтение списка Meta-страниц из локального xlsx

Открой xlsx через `openpyxl`, прочитай лист `{Niche}-{Geo}-Meta`, забери все `Meta Ads Library link` — это URL'ы которые передаются в `startUrls` actor'а.

```python
from openpyxl import load_workbook
NICHE, GEO = "{Niche}", "{Geo}"
fp = f"niches/{NICHE}-{GEO}/{NICHE}-{GEO}-competitors.xlsx"
wb = load_workbook(fp, read_only=True)
ws = wb[f"{NICHE}-{GEO}-Meta"]
rows = list(ws.iter_rows(values_only=True))
headers = rows[0]
records = [dict(zip(headers, r)) for r in rows[1:] if any(r)]
meta_urls = [r["Meta Ads Library link"] for r in records if r["Meta Ads Library link"]]
print(f"{len(meta_urls)} Meta URL'ов для прогона")
```

Если список пуст — запиши в `.md` «Meta: список конкурентов пуст, шаг пропущен» и заверши.

---

## Шаг 1. Cost preview + разбиение на батчи

### 1.1. Cost estimate

PAY_PER_EVENT `$0.005/ad`. На основе **production-факта Round 4 jewelry-UA**: 87 URL → 16 163 ads → $80.50. Среднее ~$0.93/URL для жирных ниш, ~$0.30/URL для малых.

Покажи breakdown текстом:

```
Готовлюсь запустить apify/facebook-ads-scraper через call-actor:
- объём: {N} URL × ~200 ads (среднее) = ~{N*200} объявлений
- оценка стоимости: ~{N*200} × $0.005 ≈ ${N*1}
- ожидаемое время: ~15-40 мин (3 параллельных батча)
- cap: maxTotalChargeUsd: 100
```

Затем cost gate через AskUserQuestion (на Meta это дорогой прогон — обязательно структурированный UI):

```python
AskUserQuestion(questions=[{
  "question": f"Запустить сбор Meta креативов для {NICHE}-{GEO}? Это самый объёмный шаг (~15-40 мин).",
  "header": "Cost gate",
  "multiSelect": False,
  "options": [
    {"label": "Да, полный прогон (Recommended)", "description": f"Параллельные батчи по {N} URL с cap ${cap}"},
    {"label": "Dry-run на 2 URL", "description": "Сначала проверим на двух URL чтобы понять реальный объём ads перед полным прогоном"},
    {"label": "Меньший батч (только топ-10)", "description": "Прогон по самым жирным 10 URL для оценки стоимости полного прогона"},
    {"label": "Отмена", "description": "Не запускаем"}
  ]
}])
```

### 1.2. Разбиение на батчи

Не запускай single-call по всему листу — 1-час Apify timeout режет dense pages, billing-cycle limit может aborted'нуть на середине.

**Production-стратегия (Round 4 validated):**

- N URL → батчи по **7-15 URL** каждый
- Батч 1: топ-7 самых жирных pages (с большим количеством рекламы)
- Батч 2: средние 40-50 URL (если хватит)
- Батч 3: хвостовые 20-30 URL

Запускай **все батчи параллельно одним сообщением** через несколько `call-actor` tool-calls. Apify не пересекает memory-quota между параллельными ранами одного актора.

---

## Шаг 2. Параллельный запуск actor'ов

**Только через `call-actor`** (dedicated wrapper падает 500):

```json
{
  "actor": "apify/facebook-ads-scraper",
  "async": true,
  "input": {
    "startUrls": [
      {"url": "https://www.facebook.com/ads/library/?...view_all_page_id=X1"},
      {"url": "https://www.facebook.com/ads/library/?...view_all_page_id=X2"},
      ...
    ],
    "resultsLimit": 50000,
    "activeStatus": "all"
  },
  "callOptions": {
    "maxTotalChargeUsd": 100,
    "timeout": 5400
  }
}
```

**`resultsLimit: 50000`** — это cap, фактически биллинг идёт по собранным ads, не по cap'у.
**`maxTotalChargeUsd: 100`** — обязательно. На жирных батчах реально упирается в $70-80.
**`timeout: 5400`** — 1.5 часа.

Сохрани все `runId` и `datasetId` — нужны если actor aborted'нется на billing-cycle limit (partial dataset всё равно валидный).

---

## Шаг 3. Ожидание и сбор результатов

Поллинг `get-actor-run` каждые 30-60 сек.

**Большой батч может upload 14000+ items в датасет.** `get-dataset-items` за один вызов ограничен. Если итемов >2500 — разбей download на chunks через offset/limit:

```json
{"datasetId": "X", "fields": "...slim list...", "offset": 0, "limit": 2500}
{"datasetId": "X", "fields": "...", "offset": 2500, "limit": 2500}
...
```

**ОБЯЗАТЕЛЬНО `fields=...`** иначе контекст забивается nested-объектами с image URL'ами.

Минимальный slim для адаптации:
```
adArchiveID,pageName,pageId,isActive,startDate,endDate,snapshot.displayFormat,snapshot.body.text,snapshot.title,snapshot.ctaText,snapshot.linkUrl,snapshot.images.0.originalImageUrl,snapshot.videos.0.videoSdUrl,snapshot.cards,publisherPlatform
```

Сохраняй каждый chunk в `niches/{Niche}-{Geo}/raw/meta/{datasetId}_{offset}_{end}.json`.

### Если actor abortted (billing cycle / timeout)

**Это не failure.** Partial dataset валидный. Сохрани `runId`/`datasetId`, скачай items как обычно. Если нужны ещё items для этого URL — запусти отдельный run только на missing URL'ы.

---

## Шаг 4. Обработка через helper-scripts

### 4.1. Подготовь файл-список батчей

```bash
mkdir -p niches/{Niche}-{Geo}/raw/meta
# (все chunks из шага 3 уже в этой папке)

cat > /tmp/batches.json <<EOF
[
  {"batch": 1, "items_file": "niches/{Niche}-{Geo}/raw/meta/dataset_X_0_2500.json"},
  {"batch": 1, "items_file": "niches/{Niche}-{Geo}/raw/meta/dataset_X_2500_5000.json"},
  {"batch": 2, "items_file": "niches/{Niche}-{Geo}/raw/meta/dataset_Y_full.json"},
  ...
]
EOF
```

### 4.2. (Опционально) DEAD_MEDIA_AD_IDS blacklist

Если в предыдущем прогоне Блока 3 universal-downloader провалился на каких-то ad_id (FB CDN signed URL умер раньше TTL) — добавь их в blacklist:

```bash
cat > niches/{Niche}-{Geo}/dead_media_ad_ids.json <<EOF
["1345156927489296", "1701527767839429", "1902842577769550"]
EOF
```

При первом прогоне этого файла нет — это нормально, blacklist пустой.

### 4.3. Запуск процессора

```bash
python3 skills/competitor-creatives-meta/scripts/_process_meta_raw.py "{Niche}" "{Geo}" /tmp/batches.json \
  [--dead-media niches/{Niche}-{Geo}/dead_media_ad_ids.json]
```

Скрипт делает:

1. Импортирует `_apify_adapter.adapt_item` — DCO format inference, date parsing, language detection
2. Применяет blacklist (если передан)
3. Дедуплицирует по `ad_id`
4. **Multi-key page mapping** к `meta-input` (по `page_id`, numeric UID, URL slug, lower-case page_name)
5. Маппит к colонкам `Meta page URL`, `Meta Ads Library link`, `Meta Ads Landing Page`
6. Сохраняет `Meta-RawData.xlsx` + `meta-input.json`

---

## Шаг 5. Sanity check выдачи

Summary скрипта:

```
========== Meta Block 2.2 SUMMARY ==========
Per-batch raw counts: {1: 377, 2: 14284, 3: 1505}
Total raw before dedup: 16166
After dedup + blacklist: 16163
Unmapped page_ids (not in meta-input): 4
Format distribution: {'video': 15101, 'image': 846, 'carousel': 131, 'unknown': 85}
Status: {'Active': 2234, 'Inactive': 13929}

Saved: niches/{Niche}-{Geo}/Meta-RawData.xlsx
Saved: niches/{Niche}-{Geo}/meta-input.json
```

**Sanity checks:**

1. **DCO inference сработал.** Format distribution должен содержать **только** `{video, image, carousel, unknown}`. Если видишь `DCO` в выдаче — адаптер не отработал (баг в `_apify_adapter.py`).

2. **Unmapped pages.** Если `Unmapped page_ids` > 5 — что-то не так с multi-key mapping (возможно `meta-input.json` устарел или Meta изменил формат `page_id`). Открой топ unmapped — что у них общего?

3. **Active counts.** Если `Active < 1%` от общего — possible issue с фильтрацией. Round 4 jewelry-UA: 2234/16163 ≈ 14% — норма.

4. **Топ-конкуренты — целевые?** Прочитай первые 10 page_name из дедуплицированного списка. Если видишь явно нецелевые (например `David Dolan Ally` в jewelry-UA — US-jewelry, не UA) — подскажи пользователю добавить их в «Нецелевые Meta-страницы» через cleanup в Блоке 1.

---

## Шаг 6. Финальное сообщение

> Готово. Блок 2.2 (Meta) завершён.
>
> - Собрано {N_rows} объявлений из {N_pages} страниц
> - Активных сейчас: {N_active} ({pct}%)
> - Формат-mix: {format_top_3}
> - Топ-5 страниц по активным ads: {top_pages}
> - Файл: `niches/{Niche}-{Geo}/Meta-RawData.xlsx`

Если есть `Unmapped page_ids` — отдельной секцией:
> ⚠️ {N} pages не удалось замапить к meta-input. Возможные причины: устаревший `competitors.xlsx`, изменение Meta page_id формата. Логи: niches/{Niche}-{Geo}/.meta-debug.json

---

## Чек-лист последовательности

1. ☐ Локальный xlsx из Блока 1 найден, Meta-лист непустой (шаг 0)
2. ☐ Cost preview показан, пользователь подтвердил (шаг 1.1)
3. ☐ URL'ы разбиты на батчи по 7-15 (шаг 1.2)
4. ☐ Параллельный запуск `apify/facebook-ads-scraper` через `call-actor` (шаг 2)
5. ☐ Все runs дошли до SUCCEEDED или ABORTED — partial dataset тоже валидный (шаг 3)
6. ☐ Datasets скачаны chunked через `fields=...` (шаг 3)
7. ☐ `/tmp/batches.json` сформирован со всеми paths (шаг 4.1)
8. ☐ DEAD_MEDIA blacklist подключён (если есть) (шаг 4.2)
9. ☐ `_process_meta_raw.py` отработал, summary прочитан (шаги 4.3, 5)
10. ☐ Sanity-checks прошли (DCO нет, mapping OK, активность норма) (шаг 5)
11. ☐ Финальное сообщение отправлено (шаг 6)

---

## Обработка ошибок

| Ситуация | Действие |
|---|---|
| Локальный xlsx из Блока 1 не найден | Сообщи, предложи сначала `competitor-research-block1` |
| `call-actor` HTTP 500 при запуске | Повтори через 10 сек. Если опять — сообщи, попробуй меньший батч (3-5 URL) |
| Actor abortted на billing-cycle limit | Partial dataset валидный — используй его. Пропавшие URL'ы можно догнать в отдельном run |
| `get-dataset-items` без fields = «output exceeds tokens» | Перезапусти с `fields=...` (см. шаг 3 минимальный slim) |
| `_apify_adapter.py` returns 0 adapted items |