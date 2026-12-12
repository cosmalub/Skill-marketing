---
name: competitor-insights-strategic
description: "Используй когда пользователь хочет построить визуальный дашборд / отчёт по уже собранным данным конкурентов или сгенерировать стратегические инсайты. Триггеры: 'сделай дашборд для X-Y', 'визуализация инсайтов', 'обнови дашборд', 'стратегические инсайты для X', 'передеплой', 'build dashboard for [niche]', 'PPC insights для [niche]', 'покажи инсайты для X'. Этот скилл собирает агрегаты из Google-RawData.xlsx + Meta-RawData.xlsx, скачивает медиа топ-креативов, генерирует инсайты через sub-skill в роли Senior PPC Manager, и ВСЕГДА строит дашборд из забандленного base64-шаблона через scaffold-скрипт (никогда не пишет React с нуля), собирает Vite-build и в конце даёт пользователю архив + ссылку на Netlify Drop для деплоя. Стоимость ~$1. Запускать ПОСЛЕ Блока 2 (или хотя бы одного канала). НЕ запускать если raw-данных нет."
---

# Блок 3 — Strategic Insights + Dashboard

Собирает агрегаты, генерирует стратегические инсайты через sub-skill PPC Manager, скачивает топ-креативы локально (защита от Meta CDN expiry), и строит дашборд **единственным способом**:

> **🔒 ЖЕЛЕЗНОЕ ПРАВИЛО: дашборд ВСЕГДА разворачивается из забандленного base64-шаблона через `_scaffold_dashboard.py` — и НИКАК ИНАЧЕ.**
> Claude **никогда** не пишет React/HTML-дашборд с нуля, не делает «упрощённую версию», не рендерит дашборд как Cowork artifact «по мотивам». Если scaffold по любой причине не отработал — **остановись и сообщи пользователю**, не импровизируй (см. шаг 4.1, блок «Если scaffold упал»). Эталон качества фиксируется именно тем, что код берётся из base64 байт-в-байт.

Финал: Vite-build → архив `netlify-deploy.zip` (файлы сайта **в корне архива**) → пользователю выдаётся архив через `present_files` + ссылка `https://app.netlify.com/drop` с инструкцией перетащить архив.

**Стоимость:** ~$1 (Apify media download $0.30-0.50 + Claude tokens на sub-skill $0.50-1.00).
**Время:** ~10-20 мин (build + insights generation + подготовка деплоя).

Все ответы пользователю — **на русском**. Production-инциденты — `references/agents-rules.md`.

**⚡ Принцип max автоматизации (MCP → Chrome → User)** — см. `agents-rules.md` секция 7. Финальную загрузку архива в Netlify Drop браузер блокирует программно (`file_upload` → `Not allowed`), поэтому Claude делает всё до этого жеста сам (scaffold → данные → build → архив → открытая страница Netlify), а сам drag-and-drop отдаёт пользователю с готовой ссылкой (см. шаг 4.5).

**🎛 UI для вопросов** — язык инсайтов через `AskUserQuestion` в шаге 3.9. Cost preview перед `dz_omar/universal-downloader` (~$0.50) — может быть без подтверждения (< $1). См. `agents-rules.md` секция 9.

**📁 Пути к скриптам:** во всех примерах ниже встречается `skills/competitor-insights-strategic/scripts/...` — это путь для dev-режима. При установленном плагине скрипты лежат в базовой директории скилла (строка `Base directory for this skill: ...` в начале). Если относительный путь не находит файл — используй базовую директорию скилла или автопоиск (`find "$HOME" /sessions -path "*competitor-insights-strategic/scripts/<имя>.py"`).

---

## Что на входе

- `Niche`, `Geo` — параметры пары
- Заполненные файлы из Блока 2:
  - `niches/{Niche}-{Geo}/Google-RawData.xlsx` (если Google собран)
  - `niches/{Niche}-{Geo}/Meta-RawData.xlsx` (если Meta собран)
  - `niches/{Niche}-{Geo}/{Niche}-{Geo}-competitors.xlsx` (из Блока 1)

Если ничего из Блока 2 нет — попроси пользователя сначала запустить Блок 2.

Если есть **только один канал** (Google или Meta) — дашборд строится только с одной вкладкой, это нормально.

---

## Шаг 0. Inventory — что есть в папке ниши

```bash
ls niches/{Niche}-{Geo}/
```

Минимум что должно быть для Блока 3:
- ☐ `Google-RawData.xlsx` (если Google запускали)
- ☐ `Meta-RawData.xlsx` (если Meta запускали)
- ☐ `{Niche}-{Geo}.md` (метаданные ниши)

Если нет одного из RawData — пропускаем соответствующий канал и информируем пользователя.

---

## Шаг 1. Построение агрегатов

### 1.1. Google aggregates

Если есть `Google-RawData.xlsx`:

```bash
python3 skills/competitor-insights-strategic/scripts/_build_google_aggregates.py "{Niche}" "{Geo}"
```

Output: `niches/{Niche}-{Geo}/google-aggregates.json`. Структура:
- `totals` — players, websites, ads_30d, active_ads
- `topAdFormats` — whitelist {image, video, text, carousel}
- `topCompetitors` — со списком advertisers per website
- `risingCompetitors` — top 5 свежих за 30d
- `topMediaAds`, `trendingMediaAds` — image-only для preview

### 1.2. Meta aggregates

Если есть `Meta-RawData.xlsx`:

```bash
python3 skills/competitor-insights-strategic/scripts/_build_meta_aggregates.py "{Niche}" "{Geo}"
```

Output: `niches/{Niche}-{Geo}/meta-aggregates.json`. Структура аналогична + дополнительно:
- `topLanguages`, `adDestinations`
- `topAdTexts` (повторяющиеся body.text)
- `ctaStats` (top-10 CTA Active)
- `topAds`, `trendingAds` (40 кандидатов, 20 visible, max 5 per page)

Sanity check: убедись что `Format distribution` содержит **только** `{image, video, carousel}` — нет `DCO`/`unknown`/`null` (это означает что DCO inference в Блоке 2.2 отработал).

---

## Шаг 2. Скачивание медиа-файлов (защита от Meta CDN expiry)

Meta CDN URL'ы (signed) истекают через ~72 часа (параметр `oe` = hex unix). Дашборд должен показывать креативы локально, не зависеть от Facebook CDN.

### 2.1. Подготовь список URL для скачивания

Из `meta-aggregates.json` возьми все `topAds` + `trendingAds` (max ~40 уникальных). Из raw-данных извлеки соответствующие `image_url` / `video_url` для этих `ad_id`.

```python
import json
agg = json.load(open(f"niches/{NICHE}-{GEO}/meta-aggregates.json"))
needed_ids = {a["ad_id"] for a in agg["topAds"] + agg["trendingAds"]}

# Lookup media URLs в Meta-RawData (нужны полные records, не slim'нутая копия)
# → читай из raw chunks которые лежат в niches/{Niche}-{Geo}/raw/meta/
```

### 2.2. alive() pre-filter

Применяй `alive(url)` фильтр ДО запуска downloader'а — отсей уже expired'нутые URL:

```python
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone

def alive(url):
    if not url: return False
    qs = parse_qs(urlparse(url).query)
    if "oe" not in qs: return True
    ts = int(qs["oe"][0], 16)
    return datetime.fromtimestamp(ts, tz=timezone.utc) > datetime.now(tz=timezone.utc)
```

### 2.3. Запуск `dz_omar/universal-downloader`

```json
{
  "actor": "dz_omar/universal-downloader",
  "input": {
    "URLItem": [
      {"url": "...", "fileName": "{ad_id}.mp4", "method": "GET"},
      ...
    ],
    "uniqueFileNames": false,
    "proxyConfig": {"useApifyProxy": true, "apifyProxyGroups": ["RESIDENTIAL"]}
  }
}
```

~$0.006 per file × ~40 файлов = ~$0.24.

### 2.4. Скачивание binary из KV-store

После `SUCCEEDED` забери файлы из KV-store. **Используй sub-agent** для batch-fetch (workaround inline-response bug — см. `references/agents-rules.md` секция 3):

```python
mcp__Claude_Code__Agent(
  description="Fetch N media files from Apify KV-store",
  subagent_type="general-purpose",
  prompt=f"""
Скачать {N} медиа-файлов из KV-store '{kv_store_id}' и сохранить в:
- {dashboard_dir}/public/creatives/meta-local/{ad_id}.{ext}
- niches/{niche}-{geo}/creatives/meta-local/{ad_id}.{ext}

Файлы в KV-store с ключами: image-{ad_id}.jpg или video-{ad_id}.mp4
Парсить как: open(p, 'rb').write(bytes(parsed_json['value']['data']))

В отчёте: сколько файлов сохранено, общий размер MB, missing list.
"""
)
```

### 2.5. DEAD_MEDIA_AD_IDS — что делать с пропавшими

Если downloader не вернул файл для какого-то `ad_id`:

1. Добавь его в `niches/{Niche}-{Geo}/dead_media_ad_ids.json`
2. Пере-сгенерируй `meta-aggregates.json` (`_build_meta_aggregates.py` применит blacklist, подберёт next-ranked кандидата)
3. Загрузи новые URL для замен

Не retry-download тех же ad_id — времени потеряешь.

### 2.6. Google preview (опционально)

Для Google `topMediaAds` / `trendingMediaAds` — direct image_url возвращает `s-r/google-ads-transparency`. Скачивай аналогично через `dz_omar/universal-downloader`, фильтруй `fileSizeBytes <= 1000` (placeholder-PNG 855 байт).

См. `references/agents-rules.md` секция 1 (`s-r/google-ads-transparency`) и секция 3 (placeholder filter).

---

## Шаг 3. Strategic Insights через sub-skill

Sub-skill эмулирует Senior PPC Manager. Полный prompt — `references/ppc_manager_prompt.md`.

### Вызов:

```python
mcp__Claude_Code__Agent(
    description=f"Strategic Insights for {NICHE}-{GEO}",
    subagent_type="general-purpose",
    prompt=open("skills/competitor-insights-strategic/references/ppc_manager_prompt.md").read()
              .format(NICHE=NICHE, GEO=GEO, LANGUAGE=detect_language(GEO)),
)
```

Sub-agent сохраняет в `niches/{Niche}-{Geo}/strategic-insights.json`:

```json
{
  "google_insights": [
    {"tag": "FORMAT_MIX", "title": "...", "text": "..."},
    ...5-7 инсайтов
  ],
  "meta_insights": [
    {"tag": "TOP_PLAYERS", "title": "...", "text": "..."},
    ...5-7 инсайтов
  ]
}
```

### Язык инсайтов

Определи язык target'а по `Geo` или из метаданных в `.md`:
- `UA` → `ru` или `uk` (спроси у пользователя если непонятно)
- `DE` → `de` или `en`
- `PL` → `pl` или `en`

---

## Шаг 3.9. Язык инсайтов через AskUserQuestion

Путь дашборда **не выбирается** — он всегда один (base64 → build → Netlify Drop). Спрашивай только язык инсайтов:

```python
AskUserQuestion(questions=[{
  "question": "На каком языке писать Strategic Insights?",
  "header": "Insights language",
  "multiSelect": False,
  "options": [
    {"label": "Язык гео (Recommended)", "description": f"Для {GEO}: uk/ru/de/pl/en — Claude выберет наиболее уместный"},
    {"label": "English", "description": "Удобно если будешь шерить с зарубежными коллегами"},
    {"label": "Russian", "description": "Если нужен чёткий русский независимо от гео"}
  ]
}])
```

После выбора языка — переходи к шагу 4 (он единственный, без развилок).

---

## Шаг 4. Сборка дашборда из base64 + подготовка деплоя

Развилок нет. Последовательность: scaffold из base64 (4.1) → данные (4.2) → build (4.4) → архив + ссылка Netlify (4.5).

### 4.1. Scaffold дашборда из ГОТОВОГО base64-template (ЕДИНСТВЕННЫЙ способ!)

**🔒 КРИТИЧНО — НЕ пиши React-компоненты с нуля, НИКОГДА.** В скилле забандлен production-эталонный dashboard (тот же что в jewelry-UA, хранится как base64 tar.gz). Дашборд разворачивается ТОЛЬКО через scaffold-скрипт.

**Путь к скрипту — бери из базовой директории ЭТОГО скилла, НЕ из относительного `skills/...`.**
При загрузке скилла в самом начале показана строка `Base directory for this skill: <ПУТЬ>`. Скрипт лежит в `<ПУТЬ>/scripts/_scaffold_dashboard.py`. У установленного плагина это `.../.remote-plugins/plugin_XXXX/skills/competitor-insights-strategic/scripts/...`, а относительный `skills/...` от корня проекта НЕ существует — поэтому используй именно базовую директорию.

```bash
# SKILL_DIR = базовая директория этого скилла (из строки "Base directory for this skill: ...").
# Если не уверен в пути — найди скрипт автопоиском (ограниченным, не по всему диску):
SCAFFOLD=$(find "$HOME" /sessions -path "*competitor-insights-strategic/scripts/_scaffold_dashboard.py" 2>/dev/null | head -1)
echo "scaffold: $SCAFFOLD"
# Запуск из корня проекта (где лежит папка niches/):
python3 "$SCAFFOLD" "{Niche}" "{Geo}" --date "{YYYY-MM-DD}"
```

Скрипт разворачивает **весь готовый dashboard** (18 файлов из base64 в `scripts/_dashboard_template_data.py`) в `niches/{Niche}-{Geo}/dashboard/` и подставляет плейсхолдеры (`{{NICHE}}`, `{{GEO}}`, `{{DATE}}`, `{{NICHE_LC}}`, `{{GEO_LC}}`).

**Проверка что scaffold отработал (обязательно):**

```bash
DASH="niches/{Niche}-{Geo}/dashboard"
N=$(find "$DASH" -type f \( -name "*.jsx" -o -name "*.js" -o -name "*.json" -o -name "*.html" \) | wc -l)
echo "развёрнуто файлов: $N (ожидается 18)"
```

**⛔ Если scaffold упал (скрипт не найден, import error `_dashboard_template_data`, файлов < 18):**
НЕ пиши дашборд руками, НЕ делай artifact «по мотивам». **Остановись и сообщи пользователю**: «Scaffold base64-шаблона не отработал (причина: …). Дашборд по правилам строится только из забандленного шаблона — нужно починить скрипт, а не писать с нуля.» Затем предложи: проверить путь к скрипту / переустановить плагин. Это сознательное правило: лучше остановиться, чем выдать недетерминированный дашборд.

**Почему base64, а не raw-файлы:** Cowork plugin validator не принимает nested Vite-проекты (package.json с placeholders, *.jsx, *.config.js ломают валидацию). Template упакован в base64 внутри `.py` — валидатор видит только `.py`/`.md` файлы (как в официальных плагинах Anthropic). Этот production-инцидент задокументирован в `references/agents-rules.md`.

Что разворачивается (18 файлов, идентичны эталону):
- Configs: `vite.config.js`, `tailwind.config.js`, `postcss.config.js`, `netlify.toml`, `index.html`, `package.json`
- `src/App.jsx` — header + 2 tabs (Google/Meta) + conditional rendering
- `src/main.jsx`, `src/index.css`, `src/utils/format.js`, `src/data/load.js`
- `src/components/`: **все 7 компонентов** — `KPIGrid`, `PieChartCard`, `DataTable` (с collapsible), `AdCard` (с onError fallback), `InsightBlock`, `GoogleInsights`, `MetaInsights`
- Пустые `public/data/` и `public/creatives/` (заполняются в 4.2)

**Почему так:** раньше скилл описывал какие компоненты должны быть, и Claude писал их заново каждый раз → нестабильное качество. Теперь компоненты **готовые, validated на production** — дашборд всегда выглядит одинаково хорошо.

**НЕ редактируй скопированные компоненты** без явной необходимости. Они уже содержат все production-фиксы:
- Format whitelist `{image, video, carousel}` в pie charts
- Rising Competitors `[:5]` slice
- Top Competitors `collapsible + collapseAt={20}` с «See all» кнопкой
- AdCard `onError` fallback на placeholder
- White theme, корректные tooltip-стили Recharts

### 4.2. Копирование данных ниши в public/data/

```bash
DIR="niches/{Niche}-{Geo}"
cp "$DIR/google-aggregates.json" "$DIR/dashboard/public/data/" 2>/dev/null
cp "$DIR/meta-aggregates.json" "$DIR/dashboard/public/data/" 2>/dev/null
cp "$DIR/strategic-insights.json" "$DIR/dashboard/public/data/" 2>/dev/null
cp -r "$DIR/creatives/"* "$DIR/dashboard/public/creatives/" 2>/dev/null
```

**Важно про `load.js`:** template `src/data/load.js` fetch'ит 4 файла: `google-aggregates.json`, `meta-aggregates.json`, `strategic-insights.json`, `google-screenshots-map.json`. Убедись что все 4 есть в `public/data/`. Если какого-то канала нет (например только Meta) — создай пустой `{}` для отсутствующего, чтобы fetch не падал:

```bash
# Если Google не собирался — заглушки чтобы load.js не падал
[ ! -f "$DIR/dashboard/public/data/google-aggregates.json" ] && echo '{"totals":{},"topAdFormats":[],"topCompetitors":[],"risingCompetitors":[],"topMediaAds":[],"trendingMediaAds":[]}' > "$DIR/dashboard/public/data/google-aggregates.json"
[ ! -f "$DIR/dashboard/public/data/google-screenshots-map.json" ] && echo '{"by_creative_id":{}}' > "$DIR/dashboard/public/data/google-screenshots-map.json"
```

### 4.3. (опционально) Точечная правка только по явной просьбе

Дашборд из base64-шаблона готов к build как есть — **по умолчанию ничего не трогай**.
Правка допустима ТОЛЬКО если пользователь явно и конкретно просит изменение (доп. вкладка, другой цвет, новый блок) — и тогда редактируй **конкретный компонент поверх развёрнутого base64**, а не переписывай дашборд. Расплывчатое «сделай красивее» — НЕ повод переписывать с нуля: база остаётся из base64.

### 4.4. Build dashboard (Windows-mount workaround)

**КРИТИЧНО:** Не запускай `npm install` напрямую в `niches/.../dashboard/` если папка на Windows-mount. Native binaries (`@rollup/rollup-linux-x64-gnu`) corrupted → bus error на build. См. `references/agents-rules.md` секция 3.

**Правильный flow:**

```bash
SRC="niches/{Niche}-{Geo}/dashboard"
BLD="/tmp/dashboard-build"

# Copy source files (НЕ node_modules)
rsync -a --exclude node_modules --exclude dist "$SRC/" "$BLD/"

# Build в /tmp/ (Linux native)
cd "$BLD"
npm install
npm run build

# Sync dist обратно
rsync -a "$BLD/dist/" "$SRC/dist/"
```

После build sanity check:
- `tail -1 $SRC/dist/index.html` → `</html>`
- `ls $SRC/dist/assets/` → должны быть `.js` и `.css` файлы
- `grep -c "Competitor Insights" $SRC/dist/assets/*.js` → ≥1

### 4.5. Деплой на Netlify (архив + ссылка)

Деплой **всегда** завершается одинаково: Claude готовит корректный архив, отдаёт его пользователю через `present_files` и даёт ссылку `https://app.netlify.com/drop`. Финальный drag-and-drop делает пользователь — браузер блокирует программную подстановку файла в input Netlify Drop (`file_upload` → `Not allowed`, проверено на production). Это не «лень», а ограничение платформы.

#### 4.5.1. Подготовь архив — файлы сайта В КОРНЕ архива (КРИТИЧНО!)

**Production-инцидент:** если заархивировать папку `dist/` целиком, внутри архива получится `dist/index.html`, `dist/assets/...`. Netlify развернёт сайт с корнем в `/`, а `index.html` ссылается на `/assets/...` — пути ломаются, сайт белый. **Архивировать нужно СОДЕРЖИМОЕ `dist/`, а не саму папку** — чтобы `index.html` лежал в корне zip.

```bash
DASH="niches/{Niche}-{Geo}/dashboard"
cd "$DASH/dist"            # ВАЖНО: заходим ВНУТРЬ dist
rm -f ../netlify-deploy.zip
zip -q -r ../netlify-deploy.zip . -x "*.DS_Store"
cd - >/dev/null
# Проверка: в корне архива должен быть index.html, а НЕ dist/index.html
unzip -l "$DASH/netlify-deploy.zip" | grep -E "index.html|dist/" | head
```

В выводе должно быть `index.html` (без префикса `dist/`). Если видишь `dist/index.html` — пересобери, зайдя ВНУТРЬ `dist/`.

#### 4.5.2. Отдай архив пользователю + ссылку

```python
mcp__cowork__present_files(files=[{"file_path": "<абсолютный путь>/niches/{Niche}-{Geo}/dashboard/netlify-deploy.zip"}])
```

Затем сообщением (всегда даёшь и архив, и ссылку):

> Дашборд собран. Чтобы опубликовать:
> 1. Скачай `netlify-deploy.zip` (карточка выше).
> 2. Открой **https://app.netlify.com/drop**
> 3. Перетащи архив в центр страницы — Netlify развернёт сайт за ~15 сек и даст ссылку `https://<имя>.netlify.app`.
>
> Аккаунт Netlify не обязателен для разовой публикации (с аккаунтом сайт сохранится и его можно переименовать).

#### 4.5.3. (опционально) Открой страницу в браузере и перехвати URL

Чтобы пользователю было удобнее — открой Netlify Drop в его браузере (он уже может быть залогинен), тогда останется только перетащить файл:

```python
mcp__Claude_in_Chrome__tabs_context_mcp(createIfEmpty=True)              # получить tabId
mcp__Claude_in_Chrome__navigate(url="https://app.netlify.com/drop", tabId=<tabId>)
```

**НЕ пытайся** загрузить файл через `mcp__Claude_in_Chrome__file_upload` — на Netlify Drop это возвращает `Not allowed` (браузер блокирует подстановку в их скрытый input). Не трать на это попытки.

После того как пользователь напишет «готово» (перетащил архив) — перехвати публичный URL:

```python
mcp__Claude_in_Chrome__find(query="your site is deployed, live URL link", tabId=<tabId>)
page = mcp__Claude_in_Chrome__get_page_text(tabId=<tabId>)               # ищи https://<имя>.netlify.app
```

Сообщи пользователю готовый URL и (опционально) проверь рендер: `navigate` на этот URL + `get_page_text`, убедись что в тексте есть «Competitor Insights» и обе вкладки.

#### 4.5.4. Сохрани URL в state ниши

После успешного деплоя запиши URL в `niches/{Niche}-{Geo}/artifact_id.txt` — пригодится для «передеплой / обнови дашборд» в будущем.

---

## Шаг 5. Финальное сообщение

> Готово. Блок 3 завершён — дашборд `{Niche}-{Geo}` собран из эталонного base64-шаблона.
>
> - Вкладки: Google ({google_players} игроков) + Meta ({meta_pages} страниц)
> - Инсайтов: {n_google}+{n_meta}
> - Архив для деплоя: `netlify-deploy.zip` (выдан выше) → перетащи на https://app.netlify.com/drop
> - Публичный URL (если задеплоен): {netlify_url}

Не пиши длинных постскриптумов — дай ссылку и архив, остальное пользователь посмотрит сам.
