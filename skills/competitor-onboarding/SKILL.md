---
name: competitor-onboarding
description: "Используй когда пользователь впервые запускает Competitor Research систему скиллов или просит проверить подключения. Триггеры: 'onboarding', 'настрой систему', 'первый запуск', 'проверь подключения', 'check connectors', 'хелс-чек MCP', 'настройка', 'first time setup', 'проверь что всё работает', 'готов ли я к прогону'. Этот скилл проверяет наличие и работоспособность всех нужных MCP-инструментов (Apify, Cowork built-in, Claude in Chrome, Netlify, Google Drive), запускает health-test'ы (реальные мини-вызовы), собирает дополнительные данные (Netlify team slug, Apify balance), и сохраняет config в niches/.config.json. Auto-trigger из competitor-orchestrator при первом запуске если config не найден. Использует AskUserQuestion для всех вопросов и Chrome для guided setup отсутствующих MCP."
---

# Competitor Research — Onboarding

Pre-flight setup перед использованием системы скиллов. Проверяет MCPs, делает health-test'ы, собирает токены и предпочтения, сохраняет в `niches/.config.json`.

**Время:** ~3-7 мин (зависит от количества missing MCPs)
**Стоимость:** ~$0.001 (один минимальный Apify ping для health check)

Все ответы пользователю — **на русском**. Применяем принципы:
- **MCP → Chrome → User** (см. `references/agents-rules.md` секция 7) — guided setup отсутствующих MCP через Chrome
- **AskUserQuestion для всех вопросов** (см. `references/agents-rules.md` секция 9)

---

## Когда триггерится

1. **Auto-trigger из competitor-orchestrator** при первом запуске (если `niches/.config.json` не существует)
2. **Explicit user request:**
   - «onboarding», «настрой систему», «первый раз использую»
   - «проверь подключения», «check connectors», «хелс-чек»
   - «готов ли я к прогону»

---

## Phase 0. Welcome message

Начни с приветственного сообщения:

```
👋 Добро пожаловать в Competitor Research систему!

Сейчас я проверю что все нужные подключения работают и соберу настройки.
Это разовая процедура — занимает 3-7 минут. Потом сможем сразу запускать прогоны для любых ниш.

Что буду проверять:
- ✅ Apify (обязательно) — для сбора рекламы из Google и Meta
- ✅ Cowork built-in tools — для показа таблиц и виджетов
- 🟡 Claude in Chrome — для paid SERP и Netlify deploy (рекомендуется)
- 🟡 Netlify MCP — если хочешь публичный URL дашборда
- 🟢 Google Drive MCP — опционально для шеринга xlsx

Поехали?
```

```python
AskUserQuestion(questions=[{
  "question": "Начинаем onboarding?",
  "header": "Start",
  "multiSelect": False,
  "options": [
    {"label": "Да, поехали (Recommended)", "description": "Проверим всё, ~3-7 мин"},
    {"label": "Только обязательное", "description": "Проверь только Apify + Cowork. Опциональные пропустим."},
    {"label": "Отмена", "description": "Не сейчас, вернусь позже"}
  ]
}])
```

---

## Phase 1. Inventory — что у пользователя подключено (только наши MCP)

**КРИТИЧНО:** НЕ используй `list_connectors()` без фильтра — он показывает ВСЕ коннекторы пользователя (Google Calendar, PubMed, и всё что у него установлено). Это засоряет UI и пугает пользователя.

**Правильный подход:** через `search_mcp_registry` точечно проверяем **только** нужные нам коннекторы по keyword'ам, получаем их UUID и `connected` статус.

```python
# Точечная проверка каждого нужного коннектора
apify_result = mcp__mcp-registry__search_mcp_registry(keywords=["apify"])
chrome_result = mcp__mcp-registry__search_mcp_registry(keywords=["claude in chrome", "browser"])
netlify_result = mcp__mcp-registry__search_mcp_registry(keywords=["netlify"])
drive_result = mcp__mcp-registry__search_mcp_registry(keywords=["google drive"])
```

Каждый результат содержит для каждого matching connector'а: `directoryUuid`, `name`, `description`, `connected` (bool). Из этого собираем status map:

```python
required_mcps = {
    "apify": {"connected": True/False, "uuid": "...", "required": True},
    "cowork": {"connected": True, "uuid": None, "required": True, "note": "built-in"},
}
recommended_mcps = {
    "chrome": {"connected": True/False, "uuid": "..."},
    "netlify": {"connected": True/False, "uuid": "..."},
    "drive": {"connected": True/False, "uuid": "..."},
}
```

**Покажи статус ТЕКСТОМ в чате (не через list_connectors widget)**:

```
🔍 Проверяю нужные подключения для Competitor Research...

Обязательные:
  ✅ Apify           — подключен
  ✅ Cowork built-in — встроен (всегда доступен)

Рекомендуемые:
  ✅ Claude in Chrome — подключен
  ❌ Netlify          — НЕ подключен (нужен для публичного URL дашборда)
  ❌ Google Drive     — НЕ подключен (опционально для шеринга xlsx)
```

Сохрани UUID'ы для дальнейшего использования в Phase 3 (suggest_connectors).

**Никогда не вызывай `list_connectors()`** в этом скилле — даже с фильтром. Используй текстовый статус выше + `suggest_connectors` для missing — это единственный путь который не показывает чужих коннекторов.

---

## Phase 2. Health tests — реально работают ли подключённые MCPs

Для каждого CONNECTED MCP — мини health-test через **реальный** вызов (read-only / минимальный):

### 2.1. Apify health check

```python
# Test 1: search-actors должен работать
result = mcp__apify__search-actors(query="solidcode", limit=1)
# Если возвращает >= 1 actor → ✅ ok
# Если ошибка / пустой → ⚠️ partial / ❌ failed

# Test 2: проверь наличие всех required actors
required_actors = [
  "solidcode/ads-transparency-scraper",
  "apify/facebook-ads-scraper",
  "apify/google-search-scraper",
  "s-r/google-ads-transparency",
  "dz_omar/universal-downloader",
]
for actor in required_actors:
    details = mcp__apify__fetch-actor-details(actor=actor)
    # Проверь что actor существует и accessible
```

В чате покажи прогресс:
```
⌛ Apify health check...
  ✅ search-actors работает (нашёл solidcode/ads-transparency-scraper)
  ✅ solidcode/ads-transparency-scraper — доступен
  ✅ apify/facebook-ads-scraper — доступен
  ✅ apify/google-search-scraper — доступен
  ✅ s-r/google-ads-transparency — доступен
  ✅ dz_omar/universal-downloader — доступен
```

### 2.2. Apify balance check

```python
# Используй Chrome для проверки балланса (MCP-tool для этого нет напрямую)
mcp__Claude_in_Chrome__navigate(url="https://console.apify.com/account/billing")
page = mcp__Claude_in_Chrome__get_page_text()
# Парсь баланс из текста "$XX.XX" или "Available balance"
```

Покажи в чате:
```
💰 Apify баланс: $87.50
  ✅ Достаточно для одной полной ниши (требуется ~$50-110)
  (или) ⚠️ Мало для жирной ниши. Рекомендую пополнить до $100+
```

### 2.3. Cowork built-in tests (всегда работают)

```python
# Тестировать не нужно — system tools всегда available
print("✅ Cowork built-in tools (visualize, present_files, artifact, AskUserQuestion) — available")
```

### 2.4. Claude in Chrome (если connected)

```python
mcp__Claude_in_Chrome__navigate(url="about:blank")
# Если возвращает page object без ошибки → ✅ ok
```

### 2.5. Netlify MCP (если connected)

```python
user = mcp__Netlify__netlify_user_services_reader.get_user()
# Returns user info → ✅ ok
# Также извлеки team_slug если есть
teams = mcp__Netlify__netlify_team_services_reader.get_teams()
# Если ≥ 1 team — сохрани первый team slug в config
```

### 2.6. Google Drive MCP (если connected)

```python
mcp__f3b5f537-...__search_files(query="title contains 'test'", pageSize=1)
# Returns без ошибки → ✅ ok
```

---

## Phase 3. Setup missing MCPs (через suggest_connectors + Chrome fallback)

Если какие-то required/recommended MCPs missing — используй `suggest_connectors` с **точечными UUID** только наших коннекторов. Это рендерит карточку «For your [keyword]» с кнопками Connect — пользователь кликает и подключает прямо из чата.

```python
# Собери UUIDs missing connectors из Phase 1
missing_uuids = []
if not apify_connected:
    missing_uuids.append(apify_uuid)
if not chrome_connected:
    missing_uuids.append(chrome_uuid)
if not netlify_connected:
    missing_uuids.append(netlify_uuid)
if not drive_connected:
    missing_uuids.append(drive_uuid)

# Покажи ТОЛЬКО missing наши connectors — не чужие
if missing_uuids:
    mcp__mcp-registry__suggest_connectors(
        uuids=missing_uuids,
        keywords=["research"]  # рендерится как "For your research"
    )
```

**Важно:**
- `suggest_connectors` рендерит **только переданные UUID** — никаких чужих коннекторов
- `keywords` это label сверху карточки, не фильтр — пиши одно generic noun («research», «competitors», «analysis»)

В чате коротко поясни:
> Некоторые рекомендуемые подключения отсутствуют. Карточки выше — кликни Connect на нужных. После подключения напиши «готово» или «продолжай» — перепроверю.

### Если suggest_connectors недостаточно (например для подключений которых нет в registry)

Fallback на Chrome guided flow только если коннектор отсутствует в MCP registry:

```python
mcp__Claude_in_Chrome__navigate(url="https://claude.ai/settings/connectors")
mcp__Claude_in_Chrome__read_page()
```

И в чате:
```
⌛ Открыл Settings → Connectors. Найди нужный коннектор и нажми "Connect".
После авторизации напиши «готово» — перепроверю.
```

После ответа user — re-run `search_mcp_registry` для проверки. Цикл пока не подключит или явно не пропустит.

### Что делать если Apify не подключается

Apify обязателен — без него ничего не работает. Если несколько попыток подключения не получились:
1. Покажи через Chrome `console.apify.com` для проверки аккаунта
2. AskUserQuestion: `[Попробовать ещё раз] [Пропустить onboarding и продолжить вручную] [Отмена]`

---

## Phase 4. Сбор дополнительных данных

### 4.1. Netlify team slug (если Netlify подключен)

Уже извлечён в Phase 2.5 через `get_teams()`. Если несколько team'ов — AskUserQuestion с опциями.

Если только один team — сохрани автоматически без вопросов.

### 4.2. Default Geo / Languages (опционально)

```python
AskUserQuestion(questions=[{
  "question": "Хочешь установить default Geo чтобы не выбирать каждый раз?",
  "header": "Default Geo",
  "multiSelect": False,
  "options": [
    {"label": "UA — Украина", "description": "Будет default но можно менять"},
    {"label": "DE — Германия", "description": "Будет default но можно менять"},
    {"label": "PL — Польша", "description": "Будет default но можно менять"},
    {"label": "Не устанавливать default", "description": "Спрашивать при каждом прогоне (Recommended если работаешь с разными странами)"}
  ]
}])
```

Если выбрал страну — спроси Languages аналогично через AskUserQuestion (как в orchestrator Phase 1).

### 4.3. Apify Auto-confirm threshold

```python
AskUserQuestion(questions=[{
  "question": "До какой суммы Apify прогонов запускать БЕЗ подтверждения?",
  "header": "Auto-confirm",
  "multiSelect": False,
  "options": [
    {"label": "< $1 (Recommended)", "description": "Все мелкие прогоны (Google probe, media downloads) — без вопросов"},
    {"label": "< $5", "description": "Включая solidcode для маленьких ниш"},
    {"label": "< $10", "description": "Менее консервативно, для опытных пользователей"},
    {"label": "Всегда спрашивать", "description": "Confirmation gate на КАЖДОМ Apify прогоне"}
  ]
}])
```

---

## Phase 5. Сохранение config

Собери всё в `niches/.config.json` через helper:

```bash
python3 skills/competitor-onboarding/scripts/_save_config.py update '{
  "mcp_status": {
    "apify": "ok",
    "cowork": "ok",
    "chrome": "ok",
    "netlify": "missing",
    "drive": "missing"
  },
  "apify_balance_usd": 87.50,
  "netlify_team_slug": "my-team",
  "default_geo": "UA",
  "default_languages": ["uk", "ru"],
  "auto_confirm_threshold_usd": 1.0
}'
```

Скрипт:
- Создаёт `niches/.config.json` (если нет — создаст папку `niches/`)
- Сохраняет version=1, onboarding_date=now
- Merge с существующим config'ом (если онбординг перезапускается)

---

## Phase 6. Финальное summary

Покажи итог + следующий шаг:

```
🎉 Onboarding завершён.

Статус MCPs:
  ✅ Apify (обязательно) — все 5 actors работают, баланс $87.50
  ✅ Cowork built-in — встроены
  ✅ Claude in Chrome — подключен
  ⚠️ Netlify — не подключен (можно подключить позже, без него Path A дашборда недоступен)
  ⚠️ Google Drive — не подключен (опционально)

Настройки:
  • Default Geo: UA
  • Default Languages: uk + ru
  • Auto-confirm до: $1

Конфиг сохранён в `niches/.config.json`. Перезапустить onboarding можно командой «check connectors» или «проверь подключения».

Что дальше — выбери ниже.
```

```python
AskUserQuestion(questions=[{
  "question": "Что дальше?",
  "header": "Next step",
  "multiSelect": False,
  "options": [
    {"label": "Запустить первую нишу", "description": "Передам управление competitor-orchestrator"},
    {"label": "Подключить Netlify", "description": "Открою настройки и проведу через подключение"},
    {"label": "Закончить", "description": "Onboarding завершён, потом сам скажу что делать"}
  ]
}])
```

Если выбрана «Запустить первую нишу» — **сразу передай управление `competitor-orchestrator`**. Он на Шаге 1 покажет единую всплывающую форму (`show_widget`) для сбора ниши/гео/языков/сайтов/конкурентов. **НЕ проси пользователя вводить нишу текстом** и не дублируй приглашение в чате — за сбор параметров отвечает форма оркестратора.

---

## Если что-то пошло не так

| Ситуация | Действие |
|---|---|
| Apify не подключен | Без Apify ничего не работает. Покажи через `suggest_connectors` карточку Connect + step-by-step. Не сохраняй config до подключения. |
| Один из required actors отсутствует | Сообщи имя actor'а + что нужно добавить (Apify MCP URL в Cowork Settings содержит actor names — добавь нужный) |
| Apify balance < $20 | Warning: «Мало для жирной ниши. Рекомендую пополнить до $100+. Через Chrome открыть `console.apify.com/billing`?» |
| Chrome не подключен | Optional, но без него paid SERP в Block 1 и auto-deploy Netlify не работают. Предложи setup через `suggest_connectors`. |
| Netlify не подключен | Optional. Без него Path A дашборда недоступен, но Path B (Cowork artifact) работает. |
| User говорит «не хочу настраивать» | Сохрани минимальный config со статусом «skipped» — orchestrator может работать только с required MCPs. |
| `_save_config.py` не запускается | Проверь Python ≥3.8 и writable `niches/`. В Cowork всегда работает. |

---

## Чек-лист последовательности

1. ☐ Welcome message + Phase 0 confirmation
2. ☐ Inventory нужных MCP через `search_mcp_registry` (НЕ `list_connectors`)
3. ☐ Health-test каждого CONNECTED MCP (Apify search-actors, balance, Chrome, Netlify, Drive)
4. ☐ Setup missing через `suggest_connectors` с точечными UUID
5. ☐ Сбор defaults: Netlify team_slug, default Geo/Languages, auto-confirm threshold
6. ☐ Сохранение `niches/.config.json` через `_save_config.py update`
7. ☐ Финальное summary + next step через AskUserQuestion

---

## Re-onboarding

Пользователь может перезапустить в любой момент:
- «проверь подключения», «хелс-чек», «check connectors» → этот скилл
- При перезапуске — merge с существующим config (старые settings не теряются)

Быстрая проверка без полного onboarding:

```bash
python3 skills/competitor-onboarding/scripts/_save_config.py check   # exit 0 — ok, 1 — нужен re-onboarding
python3 skills/competitor-onboarding/scripts/_save_config.py status   # human-readable summary
```
