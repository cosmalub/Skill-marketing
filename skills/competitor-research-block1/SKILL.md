---
name: competitor-research-block1
description: "Используй когда пользователь хочет найти конкурентов с активной рекламой в новой нише или гео. Триггеры: 'найди конкурентов для X', 'покажи кто рекламируется в [ниша]', 'поиск конкурентов', 'кто крутит ads по [тематика]', 'новая ниша X-Y', 'competitor search', 'который сейчас рекламирует [продукт]'. Этот скилл собирает домены конкурентов из Google SERP (органика + платные), проверяет наличие активной рекламы в Google Ads Transparency и Meta Ads Library, записывает результат в локальный xlsx-файл с двумя листами. Стоимость ~$2.50 за прогон. Это входной шаг workflow — после него идёт Блок 2 (глубокий сбор креативов) и Блок 3 (дашборд). Используй также для 'очисти нецелевых' (шаг 7 этого скилла)."
---

# Блок 1 — Поиск конкурентов

Собирает список конкурентов с активной рекламой для пары `{Niche}-{Geo}`, записывает в **локальный xlsx-файл** и презентует пользователю через `mcp__cowork__present_files`. После этого данные готовы для Блока 2 (сбор креативов).

**Стоимость:** ~$7-9 за прогон (Google SERP ~$0.50 + Google Ads probe ~$0.85 + **Meta Ads probe ~$5-7** с 5-7 short keywords × `resultsLimit: 200` + Claude for Web токены).
**Время:** ~10-20 мин (Meta probe — основная часть, ~3-8 мин).

**Важно про Meta probe:**
- **Keywords: 5-7 short (1-2 слова)** — НЕ длинные long-tail (см. шаг 1.3). Long-tail для Meta даёт 10-15 pages, short — 70-100.
- **`resultsLimit: 200`** обязателен (см. шаг 5.2).
- Эта комбинация даёт production-уровень покрытия (70-100 unique Meta pages).

Все ответы пользователю — **на русском**. Общие правила, MCP-инструменты, production-инциденты — `references/agents-rules.md`.

**⚡ Принцип max автоматизации (MCP → Chrome → User)** — см. `agents-rules.md` секция 7. Платные SERP-домены уже собираются через Claude for Web (шаг 1.5b — production-validated). Для cleanup нецелевых: если xlsx ушёл в чей-то Drive — Chrome автоматизация удаления строк в Google Sheets вместо «удали руками» (см. шаг 7).

**🎛 UI для вопросов** — см. `agents-rules.md` секция 9. Все вопросы пользователю через `AskUserQuestion` (2-4 опции) или `show_widget` (cleanup widget в шагах 4.5 и 6.5). Свободный текст — только для имени ниши и списка доменов. Никаких «да/нет» текстом.

---

## Что на входе

Параметры передаёт оркестратор (или спроси у пользователя если запустился напрямую):

- `Niche` — текстовое название (например `jewelry`, `ghostwriting`, `cosmetics`)
- `Geo` — ISO-код страны (`UA`, `DE`, `PL`, `US`)
- `Languages` — массив ISO-кодов языков для этого гео (`["uk", "ru"]`)
- `UserWebsites` — собственные сайты пользователя (опционально, но **сильно** рекомендуется)
- `CompetitorHints` — известные конкуренты для добавления вручную (опционально)

---

## Шаг 1. Генерация ключевых слов — **два РАЗДЕЛЬНЫХ набора для Google и Meta**

**КРИТИЧНО — production-инцидент 2026-05:** у Google и Meta разные алгоритмы поиска, поэтому keywords должны быть разные:

| Платформа | Что matches | Какие keywords работают |
|---|---|---|
| **Google SERP** | Точный поисковый запрос пользователя | **Long-tail informational** (3-5 слов) с глаголами «бесплатно», «скачать», «фото», «купить», «заказать», прилагательными «цена», «лучший» |
| **Meta Ads Library** | Текст внутри объявления (body.text) | **Short high-frequency** (1-2 слова) — общие термины ниши |

Длинные long-tail для Meta → ноль matches (никто не пишет «купить золотое кольцо с бриллиантом» в ad copy). Короткие для Google → нерелевантный мусор в SERP.

### 1.1. Парсинг сайтов пользователя и конкурентов (для context)

Через `mcp__workspace__web_fetch` забери метаданные `UserWebsites` + `CompetitorHints` (title + meta description первой страницы). Используй для понимания вокабуляра ниши.

### 1.2. Генерация **Google keywords** — long-tail informational (топ-10)

Это будут использоваться в шаге 1.5a (Google SERP поиск конкурентов через `apify/google-search-scraper`).

Параметры:
- **3-5 слов** в одном запросе
- Глаголы: «купить», «заказать», «доставка»
- Прилагательные: «цена», «лучший», «недорого», «отзывы»
- Локализованные на каждом языке из `Languages` (mix uk + ru если `["uk", "ru"]`)
- **10 keywords** total

Примеры для jewelry-UA:
```
1. купить серебряное кольцо
2. золотые серёжки цена
3. купити обручку Київ
4. золотий ланцюжок доставка
5. ювелірний магазин Україна
6. недорогі сережки золото
7. кольцо с бриллиантом цена
8. лучший ювелирный магазин Украина
9. персональна гравіровка прикраси
10. купити каблучку онлайн
```

Сохрани как `google_keywords` (список из 10 строк).

### 1.3. Генерация **Meta keywords** — short high-frequency (5-7 штук)

Это будут использоваться в шаге 5.1 (Meta Ads Library probe через `apify/facebook-ads-scraper`).

Параметры:
- **1-2 слова максимум** в одном запросе
- Общие термины ниши — то что бренды часто пишут в ad copy
- Локализованные на каждом языке из `Languages`
- **5-7 keywords** total (не больше — иначе будут дубликаты в матче)

Примеры для jewelry-UA:
```
1. ювелірні прикраси
2. прикраси
3. золото
4. срібло
5. украшения
6. jewelry
7. ювелирка
```

Сохрани как `meta_keywords` (список из 5-7 строк).

**Anti-pattern (что НЕ делать для Meta):**
- ❌ `купить серебряное кольцо` (4 слова — long-tail)
- ❌ `золотое обручальное кольцо` (3 слова — слишком specific)
- ❌ `недорогие женские серёжки` (3 слова с прилагательным)

**Why short works for Meta:**
- Meta Ads Library `search_type=keyword_unordered` ищет слова **в тексте объявления**
- Реклама редко содержит длинные коммерческие фразы — больше эмоциональные триггеры («скидка», «новинка», «акция»)
- Short generic term `украшения` будет найден в **тысячах** ad copies. Long-tail `купить серебряное кольцо` — в десятках.

### 1.4. Sanity-check перед запуском

Перед стартом 1.5 (Google) и 5 (Meta) — выведи в чате оба списка для прозрачности:

```
🔎 Сгенерированы keywords для двух платформ:

📊 Google (long-tail informational, для SERP-поиска):
  1. купить серебряное кольцо
  ...

📱 Meta (short high-frequency, для Ad Library probe):
  1. ювелірні прикраси
  ...

Запускаем поиск конкурентов на обеих платформах?
```

Если cobr keywords выглядят странно (слишком общие / слишком специфичные) — можно `AskUserQuestion` с опцией «перегенерировать».

---

## Шаг 1.5. Сбор доменов конкурентов через Google поиск

### 1.5a. Органические домены — `apify/google-search-scraper` через `call-actor`

**Используй `google_keywords` (long-tail informational) из шага 1.2** — НЕ `meta_keywords`.

**Только через `call-actor`** (у dedicated wrapper'а баг 500). Один прогон на все 10 Google keywords:

```json
{
  "actor": "apify/google-search-scraper",
  "async": true,
  "input": {
    "queries": "<google_keywords (10 штук long-tail) через \\n>",
    "countryCode": "{Geo}",
    "languageCode": "{Languages[0]}",
    "maxPagesPerQuery": 1,
    "mobileResults": true,
    "quickDateRange": "y1"
  }
}
```

**НЕ передавай `focusOnPaidAds: true`** — он возвращает только Shopping ads, не реальные домены конкурентов.

Из выдачи возьми `organicResults[]`, извлеки уникальные домены (host из URL, lower-case, без `www.`).

### 1.5b. Платные домены — Claude for Web (fallback)

Apify SERP не возвращает классические текстовые Google Ads (только Shopping). Чтобы поймать платных конкурентов — Claude for Web:

1. `mcp__Claude_in_Chrome__navigate` на `https://www.google.com/search?q={keyword}&hl={lang}&gl={geo}`
2. `mcp__Claude_in_Chrome__get_page_text` — извлеки текст страницы
3. Распарси блоки `Sponsored` (или `Реклама`) — там домены под объявлениями
4. Повтори для всех 10 keywords (или скажи пользователю «нужен VPN на {Geo}» если все запросы возвращают капчу)

Сохрани отдельный список платных доменов.

### 1.5c. Объединение и финальная чистка

1. Объедини органические + платные домены + `CompetitorHints`.
2. Дедуп по lower-case host.
3. **Фильтр агрегаторов и маркетплейсов** (универсально для любой ниши): `amazon.*`, `aliexpress.*`, `ebay.*`, `wikipedia.org`, `youtube.com`, `pinterest.*`, `instagram.com`, `facebook.com`, `linkedin.com`, `wildberries.ru`, `ozon.ru`, `prom.ua`, `rozetka.com.ua` (Украина), `etsy.com`, `quora.com`, `reddit.com` и т.д. Это не прямые конкуренты, не нужны в финальном списке.
4. **Фильтр UserWebsites** — отсечь любой домен из `UserWebsites` (lower-case host comparison + subdomain check).
5. Оставь топ 10-30 доменов прямых конкурентов.

Если в итоге <5 доменов — через `AskUserQuestion`:

```python
AskUserQuestion(questions=[{
  "question": f"Найдено только {N} доменов конкурентов — мало для полноценного анализа. Что делаем?",
  "header": "Few domains",
  "multiSelect": False,
  "options": [
    {"label": "Добавить CompetitorHints", "description": "Я знаю ещё конкурентов — впишу их вручную"},
    {"label": "Сменить keywords", "description": "Поправим топ-10 ключевиков и перезапустим SERP сбор"},
    {"label": "Продолжить как есть", "description": f"Работаем с {N} доменами — может быть нишевый рынок"}
  ]
}])
```

Также для **случая капчи Google** в шаге 1.5b (Claude for Web) на всех 10 keywords:

```python
AskUserQuestion(questions=[{
  "question": "Google показал капчу на всех keywords — paid SERP не собирается. Что делаем?",
  "header": "Captcha",
  "multiSelect": False,
  "options": [
    {"label": "Продолжить без paid SERP", "description": "Только органика + CompetitorHints. Качество хуже, но flow продолжается"},
    {"label": "Запустить 1.5b позже с VPN", "description": "Сохраню state, продолжим завтра когда подключишь VPN на {Geo}"}
  ]
}])
```

---

## Шаг 2. Создание `.md` файла и локального xlsx

### 2.1. Создай `.md` файл `niches/{Niche}-{Geo}/{Niche}-{Geo}.md`

Шаблон:

```markdown
# {Niche}-{Geo} Competitor Research

## Параметры
- Niche: {Niche}
- Geo: {Geo}
- Languages: {Languages}
- UserWebsites: {UserWebsites}
- CompetitorHints: {CompetitorHints}
- Дата прогона: {YYYY-MM-DD}

## Ключевые слова (топ-10)
1. ...
2. ...

## Домены конкурентов (после шага 1.5c)

| Домен | Источник |
|---|---|
| domain1.com | organic |
| domain2.com | paid |
| domain3.de | both |
| domain4.de | manual (из CompetitorHints) |

## Нецелевые сайты (помечено пользователем в шаге 7)
- (пусто, заполняется в шаге 7)

## Нецелевые Meta-страницы (помечено пользователем в шаге 7)
- (пусто, заполняется в шаге 7)

## Отфильтровано как собственный сайт пользователя
- (пусто, заполняется автоматически в шагах 3.6 и 5.5.1)

## Сайты, которые не удалось распарсить
- (если были — список из шага 1.2/1.3)
```

### 2.2. Создай локальный xlsx — canonical source

Запусти helper-скрипт через bash:

```bash
python3 skills/competitor-research-block1/scripts/_init_competitors_xlsx.py "{Niche}" "{Geo}"
```

Скрипт создаст `niches/{Niche}-{Geo}/{Niche}-{Geo}-competitors.xlsx` с двумя пустыми листами + заголовками. Если файл уже есть — не перезаписывает. Это идемпотентная операция.

**Никакого Apify / OAuth picker / `lukaskrivka/google-sheets`** — он полностью удалён из workflow (см. `references/agents-rules.md`).

---

## Шаг 3. Google Ads — пробинг через `solidcode/ads-transparency-scraper`

### 3.1. Расчёт даты

`dateFrom = today - 60 days` (формат `YYYY-MM-DD`). Передаётся в каждый вызов actor'а — соответствует требованию «активная реклама за последние 60 дней».

### 3.2. Запуск actor'а по каждому домену

`solidcode/ads-transparency-scraper` принимает **один `searchQuery` за прогон**. Для N доменов делаем N вызовов **параллельно** (несколько tool-calls в одном assistant turn).

Для каждого домена из шага 1.5c:

```json
{
  "searchQuery": "{domain}",
  "region": "{Geo}",
  "dateFrom": "{today-60d}",
  "maxResults": 100
}
```

Сохрани соответствие `runId → domain` — actor не возвращает входной домен в выдаче, маппинг придётся делать вручную.

### 3.3. Ожидание и сбор результатов

Поллинг `get-actor-run` пока статус не `SUCCEEDED`/`FAILED`. Для каждого:

- `SUCCEEDED` + есть данные → `get-dataset-items` без `fields=...` тут можно (Google небольшая выдача)
- `SUCCEEDED` + 0 items → у домена нет рекламы за 60d, запиши факт в `.md`
- `FAILED` → запиши ошибку, пропусти домен

### 3.4. Если у ВСЕХ доменов 0 объявлений

Запиши в `.md`:
```
Google Ads: ни у одного домена не найдено рекламы за последние 60 дней в регионе {Geo}.
```
Пропусти шаги 3.5-4, переходи к шагу 5 (Meta).

### 3.5. Дедупликация по `advertiserId`

Объедини выдачи всех доменов. Сгруппируй по `advertiserId`. Для каждой группы посчитай:

- `domain` — домен, через который этого рекламодателя нашли первым
- `ads_count` — число объявлений в группе
- `first_seen` — самая ранняя `firstShown`
- `last_seen` — самая поздняя `lastShown`
- `approxDaysShownMax` — макс `approxDaysShown`
- `adFormats` — уникальные `adFormat` через запятую
- `advertiserName` — `advertiserName` (одинаковый в группе)

### 3.6. Финальный фильтр UserWebsites для Google

**Перед записью в xlsx** прогони список через фильтр:

1. Если `UserWebsites` пустой — пропусти.
2. Для каждого домена из `UserWebsites`: нормализуй до корневого хоста (lower-case, без `https://`, без `www.`, без пути).
3. Для каждого рекламодателя: нормализуй его `domain`.
4. Отфильтруй если нормализованный хост = любой из `UserWebsites` **или** является сабдоменом.

Записывай отфильтрованных в `.md` раздел «Отфильтровано как собственный сайт пользователя».

---

## Шаг 4. Google Ads — запись в локальный xlsx

Для каждого уникального рекламодателя из 3.5 собери строку:

| Столбец | Источник |
|---|---|
| Website (URL) | `domain` из 3.5 |
| Компания | `advertiserName` |
| advertiserId | `advertiserId` |
| ads_count | из 3.5 |
| first_seen | `first_seen` |
| last_seen | `last_seen` |
| approxDaysShownMax | `approxDaysShownMax` |
| adFormats | `adFormats` |
| Google AdsTransparency link | `https://adstransparency.google.com/?region={Geo}&domain={domain}` |

Запись через `openpyxl` в bash:

```python
from openpyxl import load_workbook
NICHE, GEO = "{Niche}", "{Geo}"
fp = f"niches/{NICHE}-{GEO}/{NICHE}-{GEO}-competitors.xlsx"
wb = load_workbook(fp)
ws = wb[f"{NICHE}-{GEO}-Google"]
for row in rows:  # rows = list of tuples в порядке колонок
    ws.append(row)
wb.save(fp)
```

Сообщи пользователю: «Лист `{Niche}-{Geo}-Google` заполнен: {N} конкурентов с активной рекламой в Google за 60 дней».

---

## Шаг 4.5. Cleanup widget для Google — выбор нецелевых

**Сразу после заполнения листа Google** покажи пользователю интерактивный widget с чекбоксами — какие найденные сайты НЕ актуальны для дальнейших этапов.

### Генерация HTML widget

```bash
python3 skills/competitor-research-block1/scripts/_build_cleanup_widget.py "{Niche}" "{Geo}" Google > /tmp/cleanup_widget_google.html
```

Скрипт читает лист `{Niche}-{Geo}-Google`, строит HTML со всеми найденными конкурентами:
- Чекбоксы по каждому сайту (website + компания + ссылка на AdsTransparency)
- Toolbar «Отметить все / Снять все» + счётчик отмеченных
- Кнопка **«Удалить выбранные»** → `sendPrompt("Cleanup для X-Y Google. Удали из таблицы строки: \`a.com\`, \`b.io\`")`
- Кнопка **«Всё актуально — ничего не удалять»** → `sendPrompt("Cleanup для X-Y Google: всё актуально")`

### Показ widget

```python
widget_html = open("/tmp/cleanup_widget_google.html", encoding="utf-8").read()
mcp__visualize__show_widget(
  title="cleanup_google_{niche}_{geo}",
  widget_code=widget_html,
  loading_messages=["Готовлю чек-лист Google конкурентов..."]
)
```

В чате коротко поясни:
> Найдено {N} Google конкурентов. Отметь те, которые не релевантны для дальнейшего анализа — они будут удалены из таблицы и попадут в `.md` файл ниши для автоматического исключения при следующих прогонах. Если все актуальны — нажми «Всё актуально».

### Обработка ответа

Когда пользователь нажимает Submit — в чат приходит prompt через `sendPrompt`:

| Действие пользователя | Что приходит в чат |
|---|---|
| Отметил 3 и нажал «Удалить выбранные» | `"Cleanup для {Niche}-{Geo} Google. Удали из таблицы строки: \`site1.com\`, \`site2.io\`, \`site3.de\`"` |
| Ничего не отметил, нажал «Удалить выбранные» | `"Cleanup для {Niche}-{Geo} Google: ничего не отмечено, оставь как есть"` |
| Нажал «Всё актуально» | `"Cleanup для {Niche}-{Geo} Google: всё актуально, ничего не удаляй"` |

**Если есть что удалять** — запусти `_remove_rows.py`:

```bash
python3 skills/competitor-research-block1/scripts/_remove_rows.py "{Niche}" "{Geo}" Google '["site1.com","site2.io","site3.de"]'
```

Скрипт удалит строки из листа `{Niche}-{Geo}-Google` (case-insensitive match по колонке `Website (URL)`), сохранит xlsx, и допишет в `.md` файл раздел «Нецелевые сайты (помечено пользователем)» с timestamp.

**Если ничего не удалять** — пропусти remove-helper, продолжай к шагу 5.

После удаления — сообщи: «✅ Удалено {N} строк из Google листа. Они также записаны в `niches/{Niche}-{Geo}/{Niche}-{Geo}.md` — при следующих прогонах автоматически отфильтруются».

---

## Шаг 5. Meta Ads — пробинг через `apify/facebook-ads-scraper`

### 5.1. Конструирование URL для startUrls

**Используй `meta_keywords` (short 1-2 word, 5-7 штук) из шага 1.3** — НЕ `google_keywords`.

Для каждого из 5-7 Meta keywords:

```
https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country={Geo}&media_type=all&search_type=keyword_unordered&q={keyword_urlencoded}
```

**КРИТИЧНО:** без параметров `search_type=keyword_unordered` и `media_type=all` actor возвращает пустую выдачу с ошибкой `no_items`.

**Почему short keywords:** Meta Ads Library ищет слова **внутри текста объявления** (body.text). Бренды редко пишут полные коммерческие фразы — больше эмоциональные триггеры. Short generic term «украшения» матчит **тысячи** ad copies; long-tail «купить серебряное кольцо» — десятки.

Если `Languages` содержит несколько языков — добавь `&content_languages[0]=en&content_languages[1]=de` и т.д.

**Math для понимания (production jewelry-UA):**
- 5-7 short keywords × 200 resultsLimit = 1000-1400 ads
- После дедупа по pageId → **70-100 unique pages** ✓ (production-уровень)
- vs 10 long-tail × 200 = 2000 ads → но через keyword_unordered match'ат меньше → ~10-15 unique pages ❌

Так что **меньше keywords + правильные = больше уникальных pages**.

### 5.2. Запуск через `call-actor`

**Только через `call-actor`** (dedicated wrapper падает 500):

```json
{
  "actor": "apify/facebook-ads-scraper",
  "async": true,
  "input": {
    "startUrls": [
      {"url": "https://www.facebook.com/ads/library/?...keyword1"},
      {"url": "https://www.facebook.com/ads/library/?...keyword2"},
      ...
    ],
    "resultsLimit": 200,
    "activeStatus": "all"
  },
  "callOptions": {
    "maxTotalChargeUsd": 15
  }
}
```

**КРИТИЧНО — `resultsLimit: 200`** per startUrl. Это production-validated значение в комбинации с **short keywords** (5-7 штук, 1-2 слова) из шага 1.3.

**Math (production jewelry-UA Round 4):**
- **5-7 short keywords × 200 ads = 1000-1400 ads** → после дедупа по pageId → **70-100 unique pages** ✓
- Стоимость: 1000-1400 × $0.005 = **~$5-7** (меньше чем при 10 long-tail keywords!)

**Anti-pattern (что НЕ работает):**
- 10 long-tail × 30 = 300 ads → 10-15 pages ❌ (старая конфигурация)
- 10 long-tail × 200 = 2000 ads → 10-15 pages ❌ (long-tail не матчит ad body.text)
- 5 short × 30 = 150 ads → 20-30 pages 🟡 (мало per-keyword цикла)
- **5-7 short × 200 = 1000-1400 ads → 70-100 pages ✅** (PRODUCTION)

**`activeStatus: "all"`** (НЕ `"active"`) — даёт шире охват, ловит страницы которые недавно paused но скоро могут возобновить рекламу. Локально потом фильтруем по `isActive` + `startDateFormatted ≥ 60d` (см. шаг 5.5).

**`maxTotalChargeUsd: 15`** — cap чтобы не упереться выше $15 если ниша окажется неожиданно большой.

### 5.3. Ожидание

Поллинг `get-actor-run` каждые 30-60 сек. С `resultsLimit: 200` × 10 keywords прогон занимает обычно **3-10 мин**.

Если `FAILED` — запиши в `.md`, пропусти шаг 6, переходи к шагу 7.

### 5.4. Чтение со слимом fields

**Обязательно** `fields=...` иначе контекст забивается:

```json
{
  "runId": "{runId}",
  "fields": "pageId,pageName,snapshot.pageProfileUri,linkUrl,snapshot.pageCategories,snapshot.pageLikeCount,publisherPlatform,startDateFormatted,endDateFormatted,isActive"
}
```

### 5.5. Дедупликация и фильтр по дате

Сгруппируй по `pageId`. Из каждой группы оставь **одно объявление с самой свежей `startDateFormatted`**.

Затем фильтр: оставь только страницы где `startDateFormatted` не старше 60 дней **ИЛИ** `isActive: true`.

### 5.5.0. КРИТИЧНАЯ Sanity-check: достаточное покрытие?

**После дедупа** проверь количество уникальных pages:

```python
unique_pages = len(deduped_by_page_id)
print(f"Уникальных Meta-страниц после probe: {unique_pages}")

if unique_pages < 30:
    # Warning: probe вернул мало pages — возможно нужна re-probe с другими keywords
    warn_user_via_AskUserQuestion()
```

**Если `unique_pages < 30`** — что-то пошло не так. Возможные причины:

| Причина | Что делать |
|---|---|
| `resultsLimit < 200` | Перепроверь шаг 5.2 — должен быть `resultsLimit: 200` |
| Слабые keywords | Может ниша имеет специфическую терминологию, по которой ads не находятся. Попроси user'а через AskUserQuestion: `[Перегенерировать keywords] [Указать CompetitorHints] [Продолжить как есть]` |
| Узкая ниша | Реально мало рекламы в стране. Проверь через Chrome: `mcp__Claude_in_Chrome__navigate` на `https://www.facebook.com/ads/library/?country={Geo}&q={top_keyword}` — посмотри сколько ads реально есть. Если правда мало — продолжай с тем что есть, но предупреди user'а |
| `activeStatus="active"` (старая конфига) | Убедись что используется `"all"` — даёт шире охват |

**Production benchmark:**
- jewelry-UA (rich market): 90+ pages
- ghostwriting-DE (mid): 40-60 pages
- niche-XX (narrow): 15-30 pages — допустимо, но warn user'а

Если warning сработал — `AskUserQuestion`:

```python
AskUserQuestion(questions=[{
  "question": f"Meta probe нашёл всего {unique_pages} страниц. Это меньше ожидаемого (норма 50-100). Что делаем?",
  "header": "Few pages",
  "multiSelect": False,
  "options": [
    {"label": "Перезапустить probe (Recommended)", "description": "Сделаю новый прогон с другими keywords — иногда помогает"},
    {"label": "Продолжить как есть", "description": f"Работаем с {unique_pages} страницами — может быть нишевый рынок"},
    {"label": "Добавить CompetitorHints", "description": "Я знаю ещё конкурентов в этой нише — добавлю их вручную"}
  ]
}])
```

### 5.5.1. Финальный фильтр UserWebsites для Meta

Та же логика что 3.6, только применяй к `linkUrl`:

1. Нормализуй каждый домен из `UserWebsites`.
2. Для каждой Meta-страницы извлеки хост из `linkUrl`.
3. Отфильтруй если хост = `UserWebsites` или сабдомен.

**Применяй ДО нормализации `linkUrl → direct message`** (шаг 6.1), иначе строки с `direct message` нельзя сопоставить с доменом пользователя.

Записывай отфильтрованных в `.md` раздел.

### 5.6. Если выдача пустая

Запиши:
```
Meta Ads: ни одного активного объявления за 60 дней в стране {Geo} по топ-10 keywords.
```

---

## Шаг 6. Meta Ads — запись в xlsx + презентация

### 6.1. Нормализация `linkUrl → direct message`

`linkUrl` иногда указывает не на лендинг, а на «общую» Meta-страницу — значит реклама ведёт в DM. В таких случаях вместо URL пиши `direct message` (plain text).

Замени `linkUrl` на `direct message` если выполнено любое из:

1. **Пустое** — пустая строка, null, undefined
2. **Корневая Instagram без username** — host ∈ {`instagram.com`, `www.instagram.com`} И path ∈ {`""`, `/`}
3. **Mes