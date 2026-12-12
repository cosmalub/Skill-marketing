# Общие правила и production-инциденты (Competitor Research Skills)

Этот файл — справочник production-проверенных правил и workarounds. Каждый skill хранит свою копию для self-containment. Читай его, когда нужно понять **почему** в SKILL.md написано «обязательно через `call-actor`», «фильтруй placeholder PNG <1000 байт», и т.п.

---

## 1. MCP-инструменты, которые используем

### Apify-актеры

- **`solidcode/ads-transparency-scraper`** (dedicated wrapper) — Google Ads Transparency. Pure HTTP, без браузера и капч. Один `searchQuery` за прогон. Есть `dateFrom`/`dateTo` фильтр на стороне actor'а. Цена: $0.005 запуск + $0.0008 за объявление ≈ **$0.80 за 1000 ads**. Для Блока 1 — `maxResults: 100`, `dateFrom = today-60d`. Для Блока 2.1 — **`maxResults: 0` (unlimited)**, `dateFrom = today-720d`.

- **`apify/facebook-ads-scraper`** (вызывается через **`call-actor`** — у dedicated wrapper'а баг 500). Meta Ads Library (Facebook/Instagram/Threads/Messenger). Принимает `startUrls`. Возвращает: `adArchiveID`, `pageName`, `pageId`, `isActive`, `snapshot.displayFormat`, `snapshot.body.text`, `snapshot.images.0.originalImageUrl`, `snapshot.videos.0.videoSdUrl`, `snapshot.cards.*`, `publisherPlatform`, `startDate`, `endDate`. **PAY_PER_EVENT $0.005/ad (BRONZE tier).** На больших нишах (87 URL) — $30-80 за прогон. cap `maxTotalChargeUsd: 100`, `timeout: 5400`.

  **Schema требует адаптер** — см. `_apify_adapter.py` в skills/competitor-creatives-meta/scripts/.

- **`apify/google-search-scraper`** (вызывается через **`call-actor`** — баг dedicated wrapper'а 500). SERP scraper для органических конкурентов. `queries` строка с keywords через `\n`, `countryCode`, `languageCode`, `maxPagesPerQuery: 1`, `mobileResults: true`. Возвращает `organicResults[]`. **НЕ передавай `focusOnPaidAds: true`** — возвращает только Shopping ads с tracking-URL, а не реальные домены. Платные домены — через Claude for Web (1.5b).

- **`s-r/google-ads-transparency`** (PRIMARY для Google preview images, $0.01 start + $0.001 per result). Возвращает **direct `image_url`** без puppeteer/playwright. Параметры: `domain` (per-domain), `region` (ISO), `format` ("image"/"video"/"text"), `ads_count` (1-100). Output: `creative_id`, `image_url`, `format`, `lastShown`, `firstShown`, `target_domain`, `advertiserName`. Для 7 доменов ≈ 30-60 сек, ~$0.81. **Заменяет старый screenshot+crop pipeline.**

- **`dz_omar/universal-downloader`** ($0.006 per file). Скачивает URLs в KV-store. Используется для (a) Meta media (mp4/jpg signed FB CDN URLs) и (b) Google preview (image_url из s-r). Input: `URLItem: [{url, fileName, method:"GET"}]`, `uniqueFileNames: false`, `proxyConfig: {useApifyProxy: true}`. **Filter `fileSizeBytes <= 1000`** для отсева placeholder-PNG (855-байтные серые заглушки от Google).

- **`aiscraperdev/meta-ads-library-scraper`** — **DEPRECATED с 2026-05-25** для основных прогонов. Жёстко ограничен ~30 items per URL независимо от `maxResults`. Production-проверено: 29 vs 63 items на одном URL (aiscraperdev vs apify/facebook-ads-scraper). Использовать **только** для маленьких ниш (<10 URL, <30 ads/page) или dry-run.

- **`lukaskrivka/google-sheets`** — **ПОЛНОСТЬЮ УБРАН** из workflow (2026-05-25). Picker-регистрация в UI Apify Console, exit code 91, двойная Google-auth — слишком хрупко. Замена: **локальный xlsx через `openpyxl`** + презентация через `mcp__cowork__present_files`.

### Вспомогательные tools

- **`call-actor`** — универсальный invocation. Обязательно для `apify/facebook-ads-scraper` и `apify/google-search-scraper`.
- **`get-actor-run`** — статус по `runId`.
- **`get-dataset-items`** — выдача датасета. **Для Meta-actor'ов обязательно `fields=...`** иначе контекст забивается nested-объектами.
- **`get-key-value-store-record`** — чтение binary из KV-store (для медиа-файлов после universal-downloader).

### Cowork tools

- **`mcp__cowork__present_files`** — показ файлов пользователю в чате с кнопками Download/Open/Share. PRIMARY способ показа таблиц и dashboard артефактов. Не требует Drive-авторизацию.
- **`mcp__cowork__create_artifact`** — Cowork artifact (Path B для дашборда). Один artifact на пару `{Niche}-{Geo}`.
- **`mcp__visualize__read_me`** — обязательно ПЕРЕД `create_artifact` для понимания текущих CSS-переменных и контента.

### Netlify MCP (Path A для дашборда)

- `get-projects`, `update-project-name` — управление сайтом после web-upload.
- `deploy-site` — **возвращает CLI инструкции, не деплоит** by design. Деплой делает пользователь через `app.netlify.com → choose a folder`.

### Google Drive MCP

- **НЕ используется** в основном flow. Замена — `present_files`. См. AGENTS.md «Google Drive MCP — НЕ используется в основном flow».

### Claude for Web (browser tools)

- Используется для: (1) платных Google ads в Блоке 1.5b (когда apify/google-search-scraper не отдаёт), (2) Top Search texts в Блоке 3.1.6 (текст search-объявлений из Google AdsTransparency).
- **НЕ для скриншотов** — `save_to_disk: true` no-op в Cowork-режиме. Скриншоты через Apify actor'ы.

---

## 2. Cost preview и confirmation gates

**Перед любым Apify-прогоном** показывай пользователю превью и жди явное «да»:

```
Готовлюсь запустить:
- actor: apify/facebook-ads-scraper
- объём: 87 URL × ~150 ads = ~13 000 записей
- оценка стоимости: 13 000 × $0.005 ≈ $65
- ожидаемое время: ~15-30 мин (параллельные батчи)
Подтвердить запуск? (да / отмена / dry-run на 2 URL)
```

| Стоимость | Что делать |
|---|---|
| < $1 | Запусти без подтверждения, сообщи факт |
| $1–$10 | Превью + жди подтверждение |
| $10–$50 | Превью + подтверждение + предложи начать с меньшего батча |
| > $50 | Превью + подтверждение + **обязательно** предложи dry-run на 1-2 элементах |

---

## 3. Production-инциденты и workarounds

### Schema-маппинг

- **DCO format inference (apify/facebook-ads-scraper).** Возвращает `snapshot.displayFormat="DCO"` для Dynamic Creative ads. Это **не валидный** ad_format. Адаптер инферит формат из media-presence: `video_url → "video"`, `image_url → "image"`, `len(cards) > 1 → "carousel"`. Whitelist `{image, video, carousel}` обязательно.

- **`page_id` непоследовательный.** Иногда numeric Facebook UID (`100083840817532`), иногда URL slug (`Kolomatsky.gemstones`). Мульти-ключевая стратегия маппинга: (1) page_id точное совпадение, (2) numeric UID из `Meta page URL` regex `facebook\.com/(\d+)/?`, (3) URL slug из `Meta page URL`, (4) lower-case `page_name`.

- **`adFormat text↔image swap для solidcode`** (Блок 2.1 ТОЛЬКО для Google). actor возвращает с инверсией — нужно swap перед записью в Excel. Для Meta swap не нужен.

- **Quote mismatch (curly vs straight quotes).** При сравнении advertiserName из разных источников нормализуй обе строки: `s.replace(""", "'").replace(""", "'")`.

### Media и URL expiry

- **Meta CDN expiry (~72h TTL).** URL'ы Facebook CDN с параметром `oe` (Open-Expiry, hex unix timestamp) истекают через 1-3 дня. Скачивай байты **локально** через `dz_omar/universal-downloader` сразу после Блока 2.2 ($0.006 × N файлов). AdCard в дашборде грузит локальный путь — нулевая зависимость от Facebook CDN после деплоя.

- **`alive(url)` фильтр.** До download'а проверяй expiry:
  ```python
  def alive(url):
      qs = parse_qs(urlparse(url).query)
      if 'oe' not in qs: return True
      ts = int(qs['oe'][0], 16)
      return datetime.fromtimestamp(ts) > now
  ```

- **DEAD_MEDIA_AD_IDS blacklist.** Часть URL может умереть **между** scrape и download. Если universal-downloader не вернул файл — добавь ad_id в blacklist set в pipeline-скрипте, пере-запусти → выберутся next-ranked candidates per page. Не retry-download те же ad_id.

- **Placeholder PNG filter.** `s-r/google-ads-transparency` иногда возвращает image_url, которые ведут на 855-байтные серые заглушки. После download через `universal-downloader` фильтруй `fileSizeBytes <= 1000` — это плейсхолдеры, не реальные креативы.

### Windows-mount стабильность

- **Windows-mount file truncation (production-инциденты ×много).** При больших `Edit` операциях на файлах в Windows-mounted папке (Cowork mount) файл иногда сохраняется обрезанным в хвосте (5-10 строк) или с trailing null bytes. Случилось много раз: `DataTable.jsx`, `_build_meta_v3.py`, `package.json`, `index.html`, `GoogleInsights.jsx`, `MetaInsights.jsx`.

  **Чек после крупных Edit'ов на Windows-mount:**
  1. `wc -c` сравни с ожидаемым размером
  2. `tail -3` — последние строки должны быть синтаксически валидным концом
  3. Для Python: `python3 -c "import ast; ast.parse(open('f.py').read())"`
  4. Для JSON: `python3 -c "import json; json.load(open('f.json'))"`
  5. Для HTML: `tail -1` должен быть `</html>`
  6. Для JSX: `tail -3` должен заканчиваться `}`

  **Если обрезано:** не делай повторный `Edit`. Перезапиши целиком через bash heredoc `cat > file <<'EOF'` или `python3 <<'PYEOF'` + `open('f','w').write(...)`.

- **npm install on Windows-mount.** Native binaries (например `@rollup/rollup-linux-x64-gnu`) скачиваются Linux sandbox'ом в Windows-mount → corrupted → `bus error` на build. **Правильный flow:** `rsync` исходники в `/tmp/dashboard-build/`, запускай `npm install + npm run build` там, потом `rsync dist/` обратно в Windows-mount.

### MCP-инциденты

- **`get-key-value-store-record` inline-response bug.** Для маленьких файлов (<~10KB) tool возвращает inline в чат, а не в `tool-results/`. Python-скрипт сканирующий `tool-results/*.txt` не найдёт записи → broken-image. **Workaround:** для каждого пропавшего ad_id вызывай через **subagent** (Agent tool) с задачей «скачай и запиши байты в файл X».

- **Sub-agent timeout при batch-download.** Один sub-agent должен был скачать 18 PNG через `get-key-value-store-record` — таймаутнул на 80-й минуте после 4 successful downloads. Правила: (a) **не делегируй >7 binary downloads** одному sub-agent'у, (b) предпочитай `dz_omar/universal-downloader` (один прогон сохранил всё в KV-store, потом по 1 файлу в main thread), (c) sub-agent промпт обязан требовать «MCP call → bash python decode + save → next, не аккумулируй в контексте».

- **Apify billing-cycle limit.** На больших Meta-прогонах (~$70+) Apify может aborted'нуть прогон с «maximum usage for current billing cycle». Partial dataset из ABORTED run **читаемый и валидный** — используй наравне с SUCCEEDED. Сохраняй `runId` и `datasetId` для recovery.

### Прочее

- **Players ≤ Websites/Pages — инвариант KPI.** В дашборде Block 3 считай `players = len(unique(Website where non-empty))`, не по advertiserName. Один бизнес может иметь несколько Google Ads accounts. Для Meta: `players = len(unique(rootDomain(landing_page)))`, `pages = len(unique(page_name))`.

- **Format whitelist {image, video, carousel}.** Любые другие значения (null, "", "unknown", "DCO", "interactive") — исключай из выдачи (`Top Ad Formats` pie chart) и пересчитывай % на отфильтрованной сумме.

- **Rising Competitors `[:5]` максимум.** В обоих каналах (Meta + Google) ограничивай rising-список топ-5 по количеству новых ads за 30d — иначе UI визуально шумный.

- **Top Competitors `collapsible collapseAt={20}`.** Полный список конкурентов в дашборде — за collapse-кнопкой «See all (N)» если строк больше 20.

- **`mcp__visualize__read_me` обязательно ПЕРЕД `create_artifact`.** Иначе можно потерять CSS-переменные / контент. Это документировано в read_me описании tool'а.

- **Не патчить готовый HTML артефакта regex'ом / sub-agent'ом** — обрезанные файлы (production-инцидент). **Всегда rebuild from template через Python build-script** с sanity-checks (`assert html.endswith('</html>')`, `assert html.count('<script') == html.count('</script>')`).

---

## 4. Языковая дисциплина

- **Все ответы пользователю — на русском.**
- Технические термины (`adFormat`, `mediaUrl`, JSON-ключи) — **оставлять как есть** (английский, camelCase, snake_case).
- Цитаты из `.md` (заголовки секций) — оставлять на языке оригинала.
- Если в файле встретится украинский фрагмент — для пользователя переводи на русский. В обратном направлении не пиши.

---

## 5. Стоимость по блокам

### Блок 1 (поиск конкурентов)
- Google SERP (`apify/google-search-scraper`): ~$0.50 (10 keywords × 1 page)
- solidcode probe (60d, maxResults=100): ~$0.85 за 10 доменов
- Meta probe (`apify/facebook-ads-scraper` через call-actor, 10 keywords × 30 ads): ~$1.02
- **Итого Блок 1: ~$2.50–3.00 на пару Ниша–Гео**

### Блок 2 (сбор креативов)
- Google solidcode (720d, unlimited): ~$5–40 (10 доменов × 100–500 ads × $0.0008)
- Meta apify/facebook-ads-scraper (PAY_PER_EVENT $0.005/ad): **$30–80** на жирной нише (87 URL → 16K ads → $80). Малая ниша (<20 URL): $5–15.
- Media downloads (`dz_omar/universal-downloader`): ~$0.24 на 40 файлов
- Google preview (`s-r/google-ads-transparency`): ~$0.81
- **Итого Блок 2: $40–100 (зависит от объёма Meta)**

### Блок 3 (insights + dashboard)
- Strategic Insights (Claude for Web Opus tokens): ~$0.50–1.00
- Netlify deploy: бесплатно
- **Итого Блок 3: ~$1**

### Полный прогон (1+2+3)
**~$45–110 за одну пару Ниша–Гео**, в среднем $50-70.

---

---

## 7. Принцип максимальной автоматизации (MCP → Chrome → User)

**Главное правило:** пользователь не должен делать руками то, что Claude может сделать через свои инструменты. Это базовый принцип всех скиллов системы.

### Decision tree для любого действия

```
Нужно выполнить действие X
        ↓
1. Есть ли MCP-инструмент для X?
   ├─ ДА → используй MCP без дополнительных вопросов
   │       (call-actor, present_files, download_file_content, и т.д.)
   └─ НЕТ
        ↓
2. Может ли Claude in Chrome выполнить X через браузер?
   ├─ ДА → используй mcp__Claude_in_Chrome__* tools:
   │       navigate, find, click, form_input, file_upload, javascript_tool, get_page_text
   │       Покажи пользователю что делаешь в чате (короткий статус).
   │       Confirmation только перед destructive actions (удаление, отправка форм, upload).
   └─ НЕТ (OS file picker, native dialog, физический touch, OAuth первичной авторизации)
        ↓
3. Попроси пользователя сделать вручную, но:
   ├─ Используй Chrome для предварительной подготовки (открой нужную страницу,
   │    подсветь нужную кнопку через screenshot)
   ├─ Дай step-by-step инструкцию с конкретными названиями кнопок
   └─ После действия пользователя — `read_page` чтобы перехватить результат
       и продолжить автоматизированный workflow
```

### Что НЕ делать (паттерны которых надо избегать)

- ❌ «Открой Netlify и сделай drag-drop папки» — попробуй Chrome автоматизацию сначала
- ❌ «Удали эти строки в Google Sheets вручную» — Chrome navigate в sheets.google.com/d/{id}/edit + javascript_tool delete
- ❌ «Зайди в Apify Console и проверь баланс» — Chrome navigate
- ❌ «Открой Meta Ad Library и посмотри объявление X» — Chrome navigate + get_page_text
- ❌ «Скачай файл с этого сайта» — universal-downloader или Chrome navigate + download

### Confirmation gates для Chrome-действий

| Action | Confirmation требуется? |
|---|---|
| `navigate` к URL | НЕТ (read-only) |
| `find`, `read_page`, `get_page_text` | НЕТ (read-only) |
| `click` на безопасную кнопку (Open, View, Show) | НЕТ |
| `click` на destructive (Delete, Remove, Send) | **ДА** — preview + жди «да» |
| `form_input` в чужие данные (email recipient, public post) | **ДА** |
| `file_upload` | **ДА** — покажи путь + размер, жди «да» |
| `javascript_tool` (произвольный JS на странице) | **ДА** если изменяет state |
| Multi-tab workflow (open + read + close) | НЕТ (если read-only) |

### Каталог известных Chrome-workflows

Production-проверенные сценарии где Chrome заменяет manual user-action:

#### A. Netlify deploy (insights-strategic Блок 3)

```python
mcp__Claude_in_Chrome__navigate(url="https://app.netlify.com/teams/{TEAM_SLUG}/projects")
# Login через cookies (user уже авторизован в браузере)
mcp__Claude_in_Chrome__find(query="Add new project button")
mcp__Claude_in_Chrome__click(elementId=...)
mcp__Claude_in_Chrome__click("Upload your project files")
# Confirmation: «Готов upload папки {dashboard_dir}/dist/. Подтвердить?»
mcp__Claude_in_Chrome__file_upload(input_selector=..., file_path=".../dashboard/dist")
# Wait for deploy success
mcp__Claude_in_Chrome__find(query="Deploy succeeded", timeout=120)
mcp__Claude_in_Chrome__read_page()  # extract URL
# Auto-rename через Netlify MCP
```

**Если `file_upload` не работает с папками** (OS-level picker невозможно intercept'нуть) — fallback: открой страницу через Chrome, в чате попроси user'а выбрать папку в открывшемся диалоге, после чего продолжи через `read_page` чтобы перехватить URL.

#### B. Удаление строк из Google Sheets (если xlsx залит в Drive)

```python
mcp__Claude_in_Chrome__navigate(url=f"https://docs.google.com/spreadsheets/d/{file_id}/edit")
# Wait page load
mcp__Claude_in_Chrome__find(query="row containing 'unwanted_company.com'")
# Confirmation: «Удалить эти 3 строки из таблицы? Действие необратимо.»
# После «да»:
mcp__Claude_in_Chrome__javascript_tool(script="""
  // Right-click на номер строки → Delete row
  // или через keyboard shortcut
""")
mcp__Claude_in_Chrome__read_page()  # verify
```

#### C. Apify Console — проверка баланса / статуса run

```python
mcp__Claude_in_Chrome__navigate(url="https://console.apify.com/account/billing")
text = mcp__Claude_in_Chrome__get_page_text()
# Extract: balance, monthly usage, charge-events history
```

#### D. Meta Ad Library — детальный inspect конкретного ad

```python
mcp__Claude_in_Chrome__navigate(url=f"https://www.facebook.com/ads/library/?id={ad_id}")
mcp__Claude_in_Chrome__read_page()  # extract creative details, targeting hints, дополнительный context
```

#### E. Google AdsTransparency — full advertiser history

```python
mcp__Claude_in_Chrome__navigate(url=f"https://adstransparency.google.com/advertiser/{advertiser_id}?region={geo}")
mcp__Claude_in_Chrome__read_page()  # full creative grid + filters
```

#### F. Скачать landing page конкурента для анализа content

```python
mcp__Claude_in_Chrome__navigate(url=competitor_landing)
mcp__Claude_in_Chrome__get_page_text()  # full text для анализа messaging/hooks
```

### Ограничения Chrome автоматизации (когда нужен user)

1. **OS-level file picker** (`<input type="file">` dialog) — Chrome MCP может trigger'нуть его, но выбор файла делает user руками. Часто `file_upload` tool обходит это, но не всегда (зависит от impl сайта).
2. **2FA / captcha challenges** — пользователь сам подтверждает.
3. **First-time OAuth flows** (Apify / Netlify / Drive Connect) — это разовые setup-шаги, делаются один раз перед первым прогоном.
4. **Cross-origin iframes** с CSP — Chrome видит контейнер, не содержимое.
5. **Native OS dialogs** (browser print, save-as) — за пределами Chrome MCP.

### Прозрачность пользователю

Когда используешь Chrome — короткая нотификация в чате:

> ⌛ Открываю Netlify Console через браузер...
> ⌛ Загружаю папку `dashboard/dist/` (4.2 MB)...
> ✅ Deploy успешен. URL: https://random-name-12345.netlify.app
> ⌛ Переименовываю сайт в `competitor-insights-jewelry-ua`...
> ✅ Готово: https://competitor-insights-jewelry-ua.netlify.app

Это даёт user'у понимание что происходит без необходимости его участия.

---

## 9. UI для вопросов пользователю (AskUserQuestion → show_widget → text)

**Главное правило:** все вопросы пользователю формируй через структурированный UI вместо свободного текста. Это часть принципа max автоматизации (см. секция 7).

### Decision tree

```
Нужно спросить пользователя
        ↓
1. Можно сформулировать как выбор из 2-4 дискретных опций?
   ├─ ДА → AskUserQuestion (native Cowork chips/option selector)
   │       Возвращает выбор напрямую — без парсинга свободного текста.
   └─ НЕТ
        ↓
2. Опций больше 4 (например, 30 конкурентов для cleanup)?
   ├─ ДА → mcp__visualize__show_widget с кастомным HTML
   │       (checkboxes + sendPrompt). Пример — cleanup widget Блока 1.
   └─ НЕТ
        ↓
3. Свободный текст (имя ниши, список доменов, custom feedback)?
   → обычное сообщение в чате с явным форматом ответа
   (только когда дискретная структура физически невозможна)
```

### Когда использовать AskUserQuestion (most cases)

- ✅ Cost preview confirmation: `[Да, запускай] [Отмена] [Dry-run на 2 URL] [Изменить параметры]`
- ✅ Выбор канала: `[Google] [Meta] [Оба]` (multiSelect=true)
- ✅ Выбор Geo из популярных: `[UA] [DE] [PL] [US]` + текст для Other
- ✅ Выбор языка инсайтов: `[Язык гео (uk/ru/de)] [English] [Оба]`
- ✅ Что делать с существующей нишей: `[Достроить недостающее] [Пересобрать всё] [Только дашборд]`
- ✅ Path для дашборда: `[Netlify публичный URL] [Cowork artifact] [Оба]`
- ✅ Cleanup-уверенность: `[Точно удалить] [Передумал, отмени]` (двойной gate перед deletion)

### Ограничения AskUserQuestion

- **Максимум 4 опции на один вопрос** — если больше, используй `show_widget`
- **Максимум 4 вопроса в одном вызове** (батч)
- Каждый вопрос может быть single-select (default) или multi-select (`multiSelect: true`)
- Каждая опция: `label` (короткий чип, 1-5 слов) + `description` (что значит выбор)
- Если есть recommended вариант — поставь его первым с пометкой `(Recommended)`

### Когда использовать show_widget (custom HTML)

- Опций >4 (cleanup widget с 15-87 конкурентов)
- Сложная форма (несколько полей одновременно — input + dropdown + multi-select)
- Превью данных вместе с выбором (картинка/таблица + чекбоксы)
- Sliders / numeric inputs для бюджета или временных окон

Внутри widget'а: глобальная `sendPrompt(text)` отправляет message в чат как от пользователя — Claude обрабатывает структурированный prompt.

### Когда оставлять свободный текст

- **Имя ниши** — пользователь должен ввести произвольное название
- **UserWebsites / CompetitorHints** — список доменов через запятую
- **Custom feedback** на дашборд: «улучши секцию X, добавь Y»
- **Open-ended ответы** на вопросы по PPC-инсайтам, где нет финитного списка ответов

### Параметры ниши (Niche, Geo, Languages, UserWebsites) — гибридный подход

```python
# Для Geo + Languages используй AskUserQuestion с популярными вариантами
AskUserQuestion(questions=[
  {
    "question": "Какое гео исследуем?",
    "header": "Geo",
    "multiSelect": False,
    "options": [
      {"label": "UA", "description": "Украина"},
      {"label": "DE", "description": "Германия"},
      {"label": "PL", "description": "Польша"},
      {"label": "US", "description": "США (или укажи другое через Other)"}
    ]
  },
  {
    "question": "На каких языках target audience?",
    "header": "Languages",
    "multiSelect": True,
    "options": [
      {"label": "Местный + RU/EN (Recommended)", "description": "Для UA — uk + ru, для DE — de + en, и т.д."},
      {"label": "Только местный", "description": "Только uk / de / pl. Если нужен один язык."},
      {"label": "Только English", "description": "International / B2B ниши"},
      {"label": "Custom набор", "description": "Укажи через Other"}
    ]
  }
])

# Для Niche и UserWebsites — обычное текстовое сообщение:
"Какое название ниши? И через запятую перечисли твои собственные домены (UserWebsites) для фильтрации."
```

### Confirmation gates через AskUserQuestion

Все confirmation перед destructive/expensive actions — через AskUserQuestion вместо «да/нет/отмена» текстом:

```python
# Cost preview gate ($30+):
AskUserQuestion(questions=[{
  "question": f"Запустить Meta apify/facebook-ads-scraper для {NICHE}-{GEO}? Оценка стоимости ${cost}, время ~{duration} мин",
  "header": "Cost gate",
  "multiSelect": False,
  "options": [
    {"label": "Да, запускай (Recommended)", "description": f"Запускаем по {N} URL, cap ${cap}."},
    {"label": "Dry-run на 2 URL", "description": "Сначала проверим schema на двух URL за $0.02"},
    {"label": "Меньший батч", "description": "Только топ-10 самых жирных URL"},
    {"label": "Отмена", "description": "Не запускаем, обсудим параметры"}
  ]
}])
```

### Прозрачность пользователю

Пользователь видит:
- **AskUserQuestion** — Cowork рендерит chips/option selector над input box'ом
- **show_widget** — HTML карточка с inline-UI прямо в чате
- **Текст** — обычное сообщение

Это даёт structured experience: пользователь не должен думать «что напечатать», а просто кликает.

---

## 8. Что НЕ делать (top-priority)

- Не вызывай `apify/facebook-ads-scraper` или `apify/google-search-scraper` через dedicated wrapper — только через `call-actor`.
- Не передавай `focusOnPaidAds: true` в google-search-scraper.
- Не используй `aiscraperdev/meta-ads-library-scraper` для прогонов >10 URL или >30 ads/page — он capится.
- Не используй `lukaskrivka/google-sheets` — полностью удалён из workflow.
- Не используй `get-dataset-items` без `fields=...` для Meta — забивает контекст.
- Не запускай `npm install` напрямую в Windows-mounted папке.
- Не пытайся скриптом обходить Meta CDN expiry — скачивай байты локально через universal-downloader.
- Не сохраняй raw-Excel в `outputs/` — пользователь не увидит. Только в `niches/{Niche}-{Geo}/`.
- Не показывай пользователю raw-таблицы в чате — только агрегаты + ссылки на файлы.
- Не патчь готовый HTML артефакта регуляркой — rebuild from template.
- Не задавай больше одного AskUserQuestion подряд без обработки предыдущего.
- Не делегируй >7 binary downloads одному sub-agent'у — батчи.
- **Не проси пользователя делать руками то, что можно через MCP или Chrome.** Сначала проверь принцип секции 7 (MCP → Chrome → User). Это означает что нельзя писать «открой Netlify», «удали строки в Sheets», «зайди в Apify» без попытки сделать через Chrome.
- **Не запускай destructive Chrome-actions без confirmation.** Click на Delete / Remove / Send, file_upload, javascript_tool изменяющий state — всегда preview + жди «да».
- **Не повторяй Chrome navigation без явной причины.** Если страница уже открыта (read_page возвращает нужное содержимое) — не делай дополнительный navigate. Это создаёт overhead и сбрасывает state.
