---
name: competitor-orchestrator
description: "Используй этот скилл когда пользователь хочет провести конкурентную разведку рекламы (Google Ads + Meta Ads) для какой-либо ниши и страны. Триггеры: 'исследуй конкурентов', 'найди конкурентов в [нише]', 'прогон по [ниша]-[гео]', 'конкурентная разведка', 'competitor research', 'analyze competitors in [niche]', 'покажи кто рекламируется', 'кто крутит рекламу в [ниша]'. Также триггерь когда пользователь говорит 'обнови инсайты для X', 'пересобери дашборд', 'добавь нишу Y', 'покажи мои ниши'. Этот скилл — главная точка входа: он понимает намерение пользователя, собирает параметры (ниша, гео, языки, собственные сайты), показывает оценку стоимости, и спавнит нужные суб-скиллы (Блок 1 поиск, Блок 2 сбор креативов, Блок 3 дашборд). Используй ВСЕГДА когда задача связана с рекламной конкуренцией, даже если пользователь не назвал ниши явно."
---

# Competitor Research — Оркестратор

Главная точка входа в workflow конкурентной разведки. Этот скилл **не делает анализ сам** — он понимает намерение пользователя и вызывает нужные специализированные скиллы:

- **`competitor-research-block1`** — поиск конкурентов через Google SERP + Apify probe → локальный xlsx
- **`competitor-creatives-google`** — глубокий сбор Google Ads креативов
- **`competitor-creatives-meta`** — глубокий сбор Meta Ads креативов
- **`competitor-insights-strategic`** — генерация инсайтов + дашборд (Netlify SPA / Cowork artifact)

Все ответы пользователю — **на русском**.

## ⚡ Базовый принцип — максимальная автоматизация

**MCP → Chrome → User** (см. `references/agents-rules.md` секция 7).

Когда пользователю нужно сделать что-то — НИКОГДА не предлагай сделать руками **до того как** проверишь:
1. Есть ли MCP-инструмент для этого?
2. Может ли Claude in Chrome сделать через браузер? (`mcp__Claude_in_Chrome__navigate`, `click`, `form_input`, `file_upload`, `javascript_tool`, `read_page`)

Манульная инструкция — только последний резерв и даже тогда Chrome помогает (открывает страницу, перехватывает результат через `read_page`).

Confirmation gates: только перед destructive actions (delete, send, file_upload). Read-only actions — без вопросов.

Применяется ко всем вызываемым sub-skill'ам — они тоже следуют этому принципу.

## 🎛 UI для вопросов — AskUserQuestion → show_widget → text

**Все вопросы пользователю — через структурированный UI** (см. `references/agents-rules.md` секция 9).

- 2-4 опций → `AskUserQuestion` (native Cowork chips)
- >4 опций → `mcp__visualize__show_widget` с кастомным HTML (как cleanup widget в block1)
- Свободный текст (имя ниши, домены) → только когда дискретная структура невозможна

**Никаких текстовых «да / нет / отмена»** — вместо этого AskUserQuestion с правильными опциями.

---

## Шаг -1. Pre-flight check (auto-trigger onboarding если нужно)

**Перед любым действием** проверь наличие config'а через helper:

```bash
python3 skills/competitor-onboarding/scripts/_save_config.py check
```

Exit code:
- `0` → config есть и валиден → переходи к Шагу 0
- `1` → config отсутствует или поврежден → **передай управление `competitor-onboarding` skill'у**

Передача управления:
```
🔧 Это первый запуск — давай проверим подключения и настройки.
Передаю управление `competitor-onboarding` skill'у. Это разово, ~3-7 минут.

[Прочитай и следуй skills/competitor-onboarding/SKILL.md]
```

После завершения onboarding'а — управление возвращается сюда, продолжаем с Шага 0.

**Если пользователь явно говорит «check connectors», «хелс-чек», «проверь подключения»** — также вызывай `competitor-onboarding` независимо от наличия config'а.

---

## Шаг 0. Понять намерение

Пользователь может прийти с разными сигналами. Определи в какой блок workflow его отправлять.

### Карта триггеров

| Пользователь говорит... | Куда направляешь |
|---|---|
| «исследуй конкурентов в нише X в стране Y», «новая ниша X-Y», «прогон по X-Y» | **Блок 1** — `competitor-research-block1` |
| «собери креативы для X-Y», «прогон Apify для X-Y», «анализ Google рекламы для X», «Meta креативы X» | **Блок 2** — `competitor-creatives-google` и/или `competitor-creatives-meta` |
| «сделай дашборд для X-Y», «визуализация инсайтов», «передеплой X-Y», «обнови инсайты» | **Блок 3** — `competitor-insights-strategic` |
| «покажи мои ниши», «какие ниши я уже сделал», «список конкурентов из X-Y» | Прочитай `niches/` папку — отвечай без вызова других скиллов |
| «сколько стоит прогон X-Y», «оцени стоимость» | Покажи cost preview из `references/agents-rules.md` секция 5 |
| «очисти нецелевых в X-Y» | Cleanup в **Блоке 1**, шаг 7 в `competitor-research-block1` |
| «check connectors», «проверь подключения», «хелс-чек», «настрой систему», «первый запуск» | **`competitor-onboarding`** skill (см. Шаг -1) |

### Если непонятно — спроси через AskUserQuestion

Когда сигнал двусмысленный (например пользователь сказал просто «помоги с конкурентами»), вызови `AskUserQuestion` с конкретными опциями:

```
"С чем помочь по конкурентам?"
- [Найти конкурентов в новой нише (Блок 1)]
- [Собрать креативы по существующей нише (Блок 2)]
- [Сделать/обновить дашборд инсайтов (Блок 3)]
```

---

## Шаг 1. Собрать параметры ниши (единая всплывающая форма)

**При каждом запросе на исследование ниши** собирай все 5 параметров **одной всплывающей формой** через `mcp__visualize__show_widget` — НЕ пошаговыми `AskUserQuestion`, НЕ свободным текстом, НЕ чипами. Форма всплывает, пользователь заполняет все поля разом и жмёт «Продолжить» — ответы приходят одной строкой. Ниша/сайты/домены — свободный ввод, страна/языки — кнопки.

### Параметры формы

| # | Параметр | Required? | Cardinality |
|---|---|---|---|
| 1 | `Niche` | ✅ обязательно | только одна |
| 2 | `Geo` | ✅ обязательно | только одна страна |
| 3 | `Languages` | ✅ обязательно | один или несколько |
| 4 | `UserWebsites` | 🟡 можно пропустить | ноль или несколько |
| 5 | `CompetitorHints` | 🟡 можно пропустить | ноль или несколько |

### Если параметры уже названы пользователем

Не показывай форму ради уже известного. Если user сказал «прогон по jewelry-UA» → `Niche=jewelry`, `Geo=UA` уже извлечены. Покажи форму только если не хватает обязательных (или пропусти её и иди к Phase 5, если есть всё). Языки можно вывести из гео (UA→uk+ru, DE→de+en, PL→pl+en).

### Вызов формы

Вызови `mcp__visualize__show_widget(title="competitor_research_niche_form", loading_messages=["Собираю форму параметров"], widget_code=<HTML ниже>)`. HTML — canonical, вставляй как есть (можно только локализовать подписи под язык пользователя):

```html
<form class="elicit">
  <h2 class="sr-only">Форма параметров: ниша, страна, языки, свои сайты и домены конкурентов.</h2>
  <div class="elicit-header">
    <svg viewBox="0 0 20 20" fill="currentColor"><path d="M11.586 2a1.5 1.5 0 0 1 1.06.44l2.914 2.914a1.5 1.5 0 0 1 .44 1.06V16.5a1.5 1.5 0 0 1-1.5 1.5h-9a1.5 1.5 0 0 1-1.492-1.347L4 16.5v-13A1.5 1.5 0 0 1 5.5 2zM5.5 3a.5.5 0 0 0-.5.5v13a.5.5 0 0 0 .5.5h9a.5.5 0 0 0 .5-.5V7h-2.5A1.5 1.5 0 0 1 11 5.5V3zm7.04 10.304a.5.5 0 0 1 .92.392c-.295.69-.871 1.304-1.66 1.304-.487 0-.892-.234-1.2-.574-.309.34-.713.574-1.2.574-.486 0-.892-.233-1.2-.574-.31.34-.714.574-1.2.574a.5.5 0 0 1 0-1c.212 0 .52-.18.74-.696l.034-.067a.5.5 0 0 1 .886.067c.221.516.528.696.74.696.213 0 .52-.18.74-.696l.035-.067a.5.5 0 0 1 .885.067c.22.516.527.696.74.696s.519-.18.74-.696m0-4a.5.5 0 0 1 .92.392c-.295.69-.871 1.304-1.66 1.304-.487 0-.892-.234-1.2-.574-.309.34-.713.574-1.2.574-.486 0-.892-.233-1.2-.574-.31.34-.714.574-1.2.574a.5.5 0 0 1 0-1c.212 0 .52-.18.74-.696l.034-.067a.5.5 0 0 1 .886.067c.221.516.528.696.74.696.213 0 .52-.18.74-.696l.035-.067a.5.5 0 0 1 .885.067c.22.516.527.696.74.696s.519-.18.74-.696M12 5.5a.5.5 0 0 0 .5.5h2.293L12 3.207z"/></svg>
    <span>Параметры исследования</span>
  </div>
  <div class="elicit-body">
    <div class="elicit-group">
      <label class="elicit-question">Какую нишу исследуем? (только одну)</label>
      <textarea class="elicit-textarea" data-name="niche" placeholder="например: ювелирные изделия"></textarea>
    </div>
    <div class="elicit-group">
      <label class="elicit-question">В какой стране? (только одну)</label>
      <div class="elicit-pills" data-name="geo" data-multi="false">
        <button type="button" class="elicit-pill" data-value="UA — Украина">Украина</button>
        <button type="button" class="elicit-pill" data-value="PL — Польша">Польша</button>
        <button type="button" class="elicit-pill" data-value="DE — Германия">Германия</button>
        <button type="button" class="elicit-pill" data-value="Other" data-other>Другая</button>
      </div>
      <input type="text" class="elicit-other" data-for="geo" placeholder="ISO-код или название страны" hidden>
    </div>
    <div class="elicit-group">
      <label class="elicit-question">На каких языках говорят пользователи?</label>
      <div class="elicit-pills" data-name="languages" data-multi="true">
        <button type="button" class="elicit-pill" data-value="uk — украинский">Украинский</button>
        <button type="button" class="elicit-pill" data-value="ru — русский">Русский</button>
        <button type="button" class="elicit-pill" data-value="en — английский">Английский</button>
        <button type="button" class="elicit-pill" data-value="Other" data-other>Другой</button>
      </div>
      <input type="text" class="elicit-other" data-for="languages" placeholder="ISO-коды через запятую: pl, de" hidden>
    </div>
    <div class="elicit-group">
      <label class="elicit-question">Ваши сайты? (можно пропустить, можно несколько)</label>
      <textarea class="elicit-textarea" data-name="user_websites" placeholder="через запятую, без https:// — например: oniks.ua"></textarea>
    </div>
    <div class="elicit-group">
      <label class="elicit-question">Домены прямых конкурентов? (можно пропустить, можно несколько)</label>
      <textarea class="elicit-textarea" data-name="competitor_hints" placeholder="через запятую — например: gold.ua, zlato.ua"></textarea>
    </div>
  </div>
  <div class="elicit-footer">
    <button type="button" class="elicit-skip">Пропустить</button>
    <button type="button" class="elicit-submit">Продолжить</button>
  </div>
</form>
```

### После сабмита формы

Ответы приходят строкой вида:
`Параметры исследования — Niche: … · Geo: … · Languages: … · User websites: … · Competitor hints: …`

1. Распарси значения. Нормализуй домены: lower-case, убери `https://`, `www.`, пути.
2. `Geo`: извлеки ISO-код (`UA — Украина` → `UA`; «Другая» → текст из поля).
3. `Languages`: ISO-коды (`uk — украинский` → `uk`), multi-select через запятую.
4. **Валидация обязательных:** если `Niche`, `Geo` или `Languages` пусты — или пользователь нажал «Пропустить» — покажи форму ещё раз с пояснением «нужны ниша, страна и языки» (или добери недостающее коротким вопросом). **НЕ стартуй без них.**
5. `UserWebsites` / `CompetitorHints` пустые — это нормально, идём дальше.

Затем → Phase 5 (Summary + выбор задачи).

---

### Подтверждение и выбор задачи

Покажи собранное (без указания $ в чате — это пугает пользователей):

```
Параметры:
- 🎯 Niche: {Niche}
- 🌍 Geo: {Geo}
- 🗣 Languages: {Languages}
- 🌐 Свои сайты: {UserWebsites or "(не указаны)"}
- 💡 Известные конкуренты: {CompetitorHints or "(не указаны)"}

Ориентировочное время: ~30-50 мин.
```

```python
AskUserQuestion(questions=[{
  "question": "Какую задачу будем выполнять?",
  "header": "Задача",
  "multiSelect": False,
  "options": [
    {"label": "Полное исследование (Recommended)", "description": "Найти конкурентов + собрать все их креативы + построить дашборд с инсайтами. ~30-50 мин."},
    {"label": "Только найти конкурентов", "description": "Получить таблицу с конкурентами по нише. Без сбора креативов и дашборда. ~5-10 мин."},
    {"label": "Изменить параметры", "description": "Поправить ниши/гео/языки перед запуском"},
    {"label": "Отмена", "description": "Не запускаем сейчас"}
  ]
}])
```

**Важно:** не упоминай в `question` или `label` опций суммы в долларах ($) — это создаёт friction у нетехнических пользователей. Стоимость остаётся для внутреннего bookkeeping (cost preview в логах, тратах Apify) но не в UI.

Если «Изменить параметры» — вернись на нужную Phase (спроси какую).

---

## Шаг 2. Проверить существующее состояние ниши

Перед запуском проверь, есть ли уже папка `niches/{Niche}-{Geo}/` в проекте:

- **Папка существует и не пустая** → ниша уже исследовалась. Покажи пользователю текстом что уже сделано:

  ```
  Ниша jewelry-UA уже частично проанализирована:
  - Блок 1: ✅ конкуренты найдены (jewelry-UA-competitors.xlsx, 12 Google + 87 Meta)
  - Блок 2: ⚠️ только Google собран (jewelry-UA-Google-RawData.xlsx)
  - Блок 3: ❌ дашборд не построен
  ```

  И сразу AskUserQuestion:

  ```python
  AskUserQuestion(questions=[{
    "question": "Что делаем с существующей нишей jewelry-UA?",
    "header": "Resume mode",
    "multiSelect": False,
    "options": [
      {"label": "Достроить недостающее (Recommended)", "description": "Доделаем то, что ещё не собрано (например Meta + дашборд)"},
      {"label": "Только пересоздать дашборд", "description": "Из существующих данных. Без новых прогонов Apify."},
      {"label": "Пересобрать всё заново", "description": "Полный re-run, старые данные перезапишутся"},
      {"label": "Отмена", "description": "Не делаем ничего"}
    ]
  }])
  ```

- **Папка не существует** → новая ниша. Создай `niches/{Niche}-{Geo}/` и переходи к нужному блоку.

### Что значит «частично проанализирована»

| Признак | Что есть |
|---|---|
| `{Niche}-{Geo}-competitors.xlsx` | Блок 1 завершён |
| `Google-RawData.xlsx` + `google-aggregates.json` | Блок 2 Google завершён |
| `Meta-RawData.xlsx` + `meta-aggregates.json` | Блок 2 Meta завершён |
| `dashboard/dist/index.html` или Cowork artifact_id.txt | Блок 3 завершён |

---

## Шаг 3. Запуск нужного блока

Здесь ты передаёшь управление дальше. **Не выполняй сам** — вызывай суб-скилл соответствующего блока через инструкцию «прочитай `skills/<skill-name>/SKILL.md` и следуй ему с такими параметрами».

### Полный прогон (новая ниша)

Если ниша новая и пользователь подтвердил «Да, запускай»:

1. **Запусти `competitor-research-block1`** с параметрами `{Niche, Geo, Languages, UserWebsites, CompetitorHints}`. Дождись финального xlsx.
2. **Запусти параллельно `competitor-creatives-google` + `competitor-creatives-meta`** с тем же `{Niche, Geo}`. Они могут работать одновременно — Google и Meta независимы.
3. **Запусти `competitor-insights-strategic`** когда оба завершатся.

### Только один блок

| Запрос | Скилл |
|---|---|
| «найди конкурентов» | только `competitor-research-block1` |
| «собери только Google креативы» | только `competitor-creatives-google` |
| «собери только Meta креативы» | только `competitor-creatives-meta` |
| «обнови дашборд» | только `competitor-insights-strategic` |

### Несколько ниш параллельно

Если пользователь дал несколько пар (например через Phase 2 выбор «Все по очереди»):

1. Cost preview для всех (сумма)
2. Параллельный запуск sub-agents (Agent tool) — по одному на пару
3. Каждый sub-agent выполняет полный цикл (Блок 1+2+3) для своей пары
4. Финальное сообщение объединяет результаты всех

---

## Шаг 4. Финальное сообщение

После завершения нужных блоков:

```
✅ Прогон по jewelry-UA завершён.

Блок 1 — Конкуренты:
- Google: 12 рекламодателей
- Meta: 87 страниц с активной рекламой
- Файл: niches/jewelry-UA/jewelry-UA-competitors.xlsx (карточка выше)

Блок 2 — Креативы:
- Google: 7222 объявлений за 720 дней
- Meta: 16 163 объявления за 720 дней

Блок 3 — Дашборд:
- Архив: netlify-deploy.zip (карточка выше)
- Деплой: перетащи архив на https://app.netlify.com/drop
```

Презентуй итоговые файлы через `present_files`, дай ссылку на Netlify Drop. Не предлагай «что ещё сделать» — пользователь инициирует следующий шаг сам (см. orchestrator.md секция 9).
