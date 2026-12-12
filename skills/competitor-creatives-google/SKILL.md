---
name: competitor-creatives-google
description: "Используй когда пользователь хочет собрать глубокие сырые данные по рекламным креативам конкурентов в Google Ads Transparency для уже найденной ниши. Триггеры: 'собери Google креативы для X', 'история Google рекламы [niche]-[geo]', 'все объявления конкурентов в Google за 720 дней', 'Google ads scrape', 'creative collection Google', 'добей креативы Google для существующей ниши'. Этот скилл читает локальный xlsx из Блока 1 (поиск конкурентов уже завершён), запускает solidcode/ads-transparency-scraper параллельно по всем доменам с глубоким окном (dateFrom = today-720d, maxResults=0 unlimited), применяет обязательный swap adFormat text↔image (production-фикс solidcode), дедуплицирует и сохраняет в Google-RawData.xlsx. Стоимость $5-40 за прогон в зависимости от размера ниши. Запускать ПОСЛЕ Блока 1 и независимо от Meta — оба канала могут работать параллельно."
---

# Блок 2.1 — Сбор Google Ads креативов

Читает локальный xlsx из Блока 1 (список доменов конкурентов), запускает `solidcode/ads-transparency-scraper` параллельно по каждому домену **с глубоким окном** (720 дней), применяет фикс `adFormat text↔image`, сохраняет в `Google-RawData.xlsx`.

**Стоимость:** $5-40 за прогон (10 доменов × 100-500 креативов × $0.0008 + 10 × $0.005 запуск).
**Время:** ~5-15 мин (параллельные actor runs).

Все ответы пользователю — **на русском**. Общие правила, MCP-tools, инциденты — `references/agents-rules.md`.

**⚡ Принцип max автоматизации (MCP → Chrome → User)** — см. `agents-rules.md` секция 7. Если нужно посмотреть детали по конкретному advertiser или проверить статус Apify run — используй `mcp__Claude_in_Chrome__navigate` к соответствующим страницам, не проси user'а делать руками.

**🎛 UI для вопросов** — все confirmation gates и выборы через `AskUserQuestion`, не через свободный текст «да/нет». См. `agents-rules.md` секция 9 и шаг 2 ниже (cost preview gate).

---

## Что на входе

- `Niche`, `Geo` — параметры пары
- Существующий локальный xlsx `niches/{Niche}-{Geo}/{Niche}-{Geo}-competitors.xlsx` с заполненным листом `{Niche}-{Geo}-Google` из Блока 1

Если xlsx нет — попроси пользователя сначала запустить Блок 1 (`competitor-research-block1`).

---

## Шаг 0. Чтение списка доменов из локального xlsx

Открой `niches/{Niche}-{Geo}/{Niche}-{Geo}-competitors.xlsx` через `openpyxl`, прочитай лист `{Niche}-{Geo}-Google`, забери колонки `Website (URL)` и `Компания`. Сохрани локально как `niches/{Niche}-{Geo}/google-input.json`.

```python
from openpyxl import load_workbook
import json
NICHE, GEO = "{Niche}", "{Geo}"
fp = f"niches/{NICHE}-{GEO}/{NICHE}-{GEO}-competitors.xlsx"
wb = load_workbook(fp, read_only=True)
ws = wb[f"{NICHE}-{GEO}-Google"]
rows = list(ws.iter_rows(values_only=True))
headers = rows[0]
records = [dict(zip(headers, r)) for r in rows[1:] if any(r)]
domains = [r["Website (URL)"] for r in records if r["Website (URL)"]]
print(f"{len(domains)} доменов для прогона")
```

Если список пуст — запиши в `.md` файл «Google: список конкурентов пуст, шаг пропущен» и заверши.

---

## Шаг 1. Расчёт даты

`dateFrom = today - 7 days` в формате `YYYY-MM-DD`. Это **глубокое** окно — собираем всю историю креативов за 2 года.

Это отличается от Блока 1, где `dateFrom = today-60d` (только активная реклама за 60d). Здесь смотрим долгосрочную картину: какие креативы крутили, какие форматы доминировали, тренды.

---

## Шаг 2. Cost preview gate — через AskUserQuestion

Покажи breakdown текстом + сразу AskUserQuestion (никакого свободного «да/отмена»):

```
Готовлюсь запустить solidcode/ads-transparency-scraper для Google:
- объём: {N} доменов × ~500 креативов (максимум) = ~{N * 500} объявлений
- оценка стоимости: {N} × $0.005 + ~50000 × $0.0008 ≈ ${cost}
- ожидаемое время: ~5-15 мин (параллельные runs)
```

```python
AskUserQuestion(questions=[{
  "question": f"Запустить сбор Google креативов для {NICHE}-{GEO}? Займёт ~5-15 мин.",
  "header": "Cost gate",
  "multiSelect": False,
  "options": [
    {"label": "Да, запускай (Recommended)", "description": f"Параллельный прогон по {N} доменам с maxResults=0 (unlimited)"},
    {"label": "Меньший батч (топ-5 доменов)", "description": "Только самые жирные, чтобы оценить объём перед полным прогоном"},
    {"label": "Отмена", "description": "Не запускаем сейчас"}
  ]
}])
```

Если cost > $10 — обязательно жди явный выбор первой опции. Если < $10 — можешь запустить сразу с информированием.

---

## Шаг 3. Параллельный запуск actor'ов

`solidcode/ads-transparency-scraper` принимает **один `searchQuery` за прогон**. Для N доменов делаем N вызовов **в одном assistant turn** (несколько tool-calls параллельно).

Для каждого домена:

```json
{
  "searchQuery": "{domain}",
  "region": "{Geo}",
  "dateFrom": "{today-720d}",
  "maxResults": 0
}
```

**КРИТИЧНО:** `maxResults: 0` означает **unlimited**. По умолчанию у dedicated wrapper `maxResults: 100` — этого мало для 720d-окна. Production-инцидент jewelry-UA: первый прогон без `maxResults` собрал 100 ads вместо реальных 2200 у `stolychnashop.com.ua` — пришлось перезапускать все 13 доменов.

Сохрани соответствие `runId → domain` — actor не возвращает входной домен в выдаче, маппинг ручной.

---

## Шаг 4. Ожидание и сбор результатов

Поллинг `get-actor-run` пока статус не `SUCCEEDED`/`FAILED`. Для каждого:

- `SUCCEEDED` + данные → `get-dataset-items` без `fields=...` тут можно (Google небольшая выдача с плоской схемой)
- `SUCCEEDED` + 0 items → у домена нет рекламы за 720d
- `FAILED` → запиши ошибку, пропусти домен

Сохрани сырую выдачу каждого домена в `niches/{Niche}-{Geo}/raw/google/{domain}.json`. Это нужно для последующего helper-скрипта.

---

## Шаг 5. Обработка через helper-script

Создай файл-список с путями к raw-JSON'ам:

```bash
mkdir -p niches/{Niche}-{Geo}/raw/google
# (сохрани каждый dataset как отдельный JSON в этой папке через get-dataset-items)

cat > /tmp/paths.json <<EOF
[
  {"domain": "example.com", "advertiserName": null, "items_file": "niches/{Niche}-{Geo}/raw/google/example.com.json"},
  ...
]
EOF
```

Запусти процессор:

```bash
python3 skills/competitor-creatives-google/scripts/_process_google_raw.py "{Niche}" "{Geo}" /tmp/paths.json
```

Скрипт делает:

1. Читает все raw JSON'ы
2. Применяет **`swap_ad_format` (text↔image)** для каждой строки — это обязательно (production-фикс)
3. Маппит `domain` к строке (`Website (URL)`)
4. Дедуплицирует по `creativeId`
5. Сохраняет `Google-RawData.xlsx` и `google-input.json`

---

## Шаг 6. Sanity check выдачи

После завершения скрипта проверь summary:

```
========== Google Block 2.1 SUMMARY ==========
Total raw rows:    7222
After dedup:       7222
Unique advertisers:18
Unique websites:   11
Format distribution:
  image: 4521
  video: 2330
  text: 287
  carousel: 84

Saved: niches/{Niche}-{Geo}/Google-RawData.xlsx
Saved: niches/{Niche}-{Geo}/google-input.json
```

**Sanity checks:**

- **`Format distribution` — нет ли `unknown` / `""` / `null`?** Если есть >1% — что-то не так с swap'ом, проверь raw-данные на наличие странных значений `adFormat`.

- **Players ≤ Websites — инвариант KPI.** Если `Unique advertisers > Unique websites`, нормально (один advertiserId может соответствовать одному website через альясы). Но если 2× больше — флаг, возможно нужно групповать по website.

- **Production-факт jewelry-UA Round 4:** 7222 креатива, 11 уникальных сайтов, 18 advertiserId. Жирная ниша.

---

## Шаг 7. Финальное сообщение

> Готово. Блок 2.1 (Google) завершён.
>
> - Собрано {N_rows} креативов за 720 дней
> - {N_advertisers} рекламодателей, {N_websites} уникальных сайтов
> - Доминирующие форматы: {format_top_3}
> - Файл: `niches/{Niche}-{Geo}/Google-RawData.xlsx`

Не презентуй xlsx через `present_files` — это raw-data, пользователь обычно не открывает напрямую. Презентовать будем итоговый дашборд (Блок 3).

---

## Чек-лист последовательности

1. ☐ Локальный xlsx из Блока 1 найден и читается (шаг 0)
2. ☐ Список доменов извлечён в `google-input.json` или непустой
3. ☐ `dateFrom = today-720d` рассчитан (шаг 1)
4. ☐ Cost preview показан, пользователь подтвердил (шаг 2)
5. ☐ Параллельный запуск `solidcode/ads-transparency-scraper` с `maxResults: 0` (шаг 3)
6. ☐ Все runs дошли до SUCCEEDED или FAILED, raw-JSON'ы сохранены в `raw/google/` (шаг 4)
7. ☐ `_process_google_raw.py` отработал успешно с swap text↔image (шаг 5)
8. ☐ Summary прочитан, sanity-checks прошли (шаг 6)
9. ☐ Финальное сообщение отправлено (шаг 7)

---

## Обработка ошибок

| Ситуация | Действие |
|---|---|
| Локальный xlsx из Блока 1 не найден | Сообщи пользователю, предложи сначала запустить `competitor-research-block1` |
| Один или несколько `solidcode` runs FAILED | Запиши в `.md`, пропусти эти домены, продолжай по остальным |
| `solidcode` вернул `maxResults` ads, но домен заведомо больше | Проверь что передал `maxResults: 0`. Если да — это потолок (редко >5K на домен), нормально |
| После swap'а `adFormat` всё ещё `unknown` >5% | Проверь raw-данные напрямую — возможно solidcode добавил новые форматы |
| `openpyxl.save()` падает | Файл открыт в Excel — попроси пользователя закрыть и повтори |
| Скрипт не нашёл raw-JSON по пути | Проверь что `get-dataset-items` сохранил выдачу. Если tool вернул inline в чат — используй sub-agent для batch-fetch (см. agents-rules.md секция 3) |

Все production-инциденты — `references/agents-rules.md` секция 3.
