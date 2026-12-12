#!/usr/bin/env python3
"""
Генерирует HTML widget с чекбоксами для cleanup нецелевых конкурентов.

Читает соответствующий лист xlsx и строит интерактивный UI:
- Список всех найденных сайтов / страниц с чекбоксами
- Кнопка Submit вызывает sendPrompt() в Cowork
- Если ничего не отмечено → sendPrompt("Всё актуально, ничего не удаляй")
- Если отмечено → sendPrompt с явным списком "Удали из таблицы: X, Y, Z"

Использование:
    python3 _build_cleanup_widget.py <Niche> <Geo> <channel>

Output: печатает готовый HTML в stdout — Claude передаёт его в mcp__visualize__show_widget.

Пример:
    python3 _build_cleanup_widget.py jewelry UA Google > /tmp/cleanup_google.html
"""
import sys
import os
import json
import html
from openpyxl import load_workbook

if len(sys.argv) != 4:
    print("Usage: python3 _build_cleanup_widget.py <Niche> <Geo> <channel>", file=sys.stderr)
    sys.exit(1)

NICHE, GEO, CHANNEL = sys.argv[1], sys.argv[2], sys.argv[3]
if CHANNEL not in ("Google", "Meta"):
    print(f"ERROR: channel must be 'Google' or 'Meta'", file=sys.stderr)
    sys.exit(2)

xlsx_path = f"niches/{NICHE}-{GEO}/{NICHE}-{GEO}-competitors.xlsx"
if not os.path.exists(xlsx_path):
    print(f"ERROR: {xlsx_path} not found", file=sys.stderr)
    sys.exit(2)

sheet_name = f"{NICHE}-{GEO}-{CHANNEL}"
wb = load_workbook(xlsx_path, read_only=True)
if sheet_name not in wb.sheetnames:
    print(f"ERROR: sheet {sheet_name} not found", file=sys.stderr)
    sys.exit(2)

ws = wb[sheet_name]
rows = list(ws.iter_rows(values_only=True))
if len(rows) < 2:
    print(f"INFO: sheet {sheet_name} is empty", file=sys.stderr)
    sys.exit(0)

headers = rows[0]
records = [dict(zip(headers, r)) for r in rows[1:] if any(r)]

# --- Build widget HTML ---
# Channel-specific column choices
if CHANNEL == "Google":
    match_col = "Website (URL)"
    secondary_col = "Компания"
    secondary_label = "Компания"
    link_template = lambda r: r.get("Google AdsTransparency link") or ""
else:  # Meta
    match_col = "Meta page name"
    secondary_col = "Meta Ads Landing Page"
    secondary_label = "Landing"
    link_template = lambda r: r.get("Meta Ads Library link") or ""

channel_label = "Google Ads" if CHANNEL == "Google" else "Meta Ads"

# Build items
items_html_parts = []
for r in records:
    match_val = r.get(match_col) or ""
    secondary = r.get(secondary_col) or ""
    link = link_template(r)
    if not match_val:
        continue

    # Safe escape для атрибута value (data-value)
    safe_match = html.escape(str(match_val), quote=True)
    safe_label = html.escape(str(match_val))
    safe_secondary = html.escape(str(secondary)) if secondary else ""
    safe_link = html.escape(link, quote=True) if link else ""

    secondary_block = f'<span class="cleanup-secondary">{safe_secondary}</span>' if safe_secondary else ""
    # Cowork widget рендерится в sandbox iframe — обычный <a target="_blank"> не работает.
    # Используем onClick + window.open с fallback на sendPrompt если popup blocked.
    link_block = (
        f'<button type="button" class="cleanup-link" onclick="openExternal(event, \'{safe_link}\')" title="Открыть в новой вкладке">↗</button>'
        if safe_link else ""
    )

    items_html_parts.append(f'''
      <label class="cleanup-item">
        <input type="checkbox" value="{safe_match}" />
        <span class="cleanup-content">
          <span class="cleanup-primary">{safe_label}</span>
          {secondary_block}
        </span>
        {link_block}
      </label>
    ''')

items_html = "\n".join(items_html_parts)
total = len(records)

widget_html = f'''
<style>
  :root {{ color-scheme: light dark; }}
  .cleanup-root {{
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    color: var(--text-primary, #171717);
    max-width: 720px;
    margin: 0 auto;
    padding: 16px;
  }}
  .cleanup-header {{
    margin-bottom: 12px;
  }}
  .cleanup-title {{
    font-size: 18px;
    font-weight: 600;
    margin: 0 0 4px 0;
  }}
  .cleanup-subtitle {{
    font-size: 14px;
    color: var(--text-secondary, #525252);
    margin: 0;
  }}
  .cleanup-toolbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 12px 0 8px 0;
    font-size: 13px;
  }}
  .cleanup-toolbar button {{
    background: none;
    border: none;
    color: var(--accent, #4f46e5);
    cursor: pointer;
    font-size: 13px;
    padding: 4px 0;
  }}
  .cleanup-toolbar button:hover {{ text-decoration: underline; }}
  .cleanup-counter {{
    color: var(--text-secondary, #525252);
    font-variant-numeric: tabular-nums;
  }}
  .cleanup-list {{
    border: 1px solid var(--border, #e5e5e5);
    border-radius: 8px;
    background: var(--surface, #fff);
    overflow: hidden;
    max-height: 480px;
    overflow-y: auto;
  }}
  .cleanup-item {{
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    border-bottom: 1px solid var(--border, #e5e5e5);
    cursor: pointer;
    transition: background 0.1s;
  }}
  .cleanup-item:last-child {{ border-bottom: none; }}
  .cleanup-item:hover {{ background: var(--surface-hover, #f5f5f5); }}
  .cleanup-item input[type=checkbox] {{
    margin: 0;
    flex-shrink: 0;
    cursor: pointer;
  }}
  .cleanup-content {{
    flex: 1;
    display: flex;
    flex-direction: column;
    min-width: 0;
  }}
  .cleanup-primary {{
    font-size: 14px;
    font-weight: 500;
    word-break: break-all;
  }}
  .cleanup-secondary {{
    font-size: 12px;
    color: var(--text-secondary, #525252);
    margin-top: 2px;
    word-break: break-all;
  }}
  .cleanup-link {{
    color: var(--accent, #4f46e5);
    background: transparent;
    border: none;
    text-decoration: none;
    font-size: 16px;
    flex-shrink: 0;
    padding: 4px 8px;
    cursor: pointer;
    font-family: inherit;
  }}
  .cleanup-link:hover {{
    text-decoration: underline;
    background: var(--surface-hover, #f5f5f5);
    border-radius: 4px;
  }}
  .cleanup-submit {{
    margin-top: 16px;
    width: 100%;
    padding: 12px 16px;
    background: var(--accent, #4f46e5);
    color: white;
    border: none;
    border-radius: 8px;
    font-size: 15px;
    font-weight: 500;
    cursor: pointer;
    transition: background 0.1s;
  }}
  .cleanup-submit:hover {{ background: var(--accent-hover, #4338ca); }}
  .cleanup-submit:disabled {{ opacity: 0.6; cursor: not-allowed; }}
  .cleanup-skip {{
    margin-top: 8px;
    width: 100%;
    padding: 10px 16px;
    background: transparent;
    color: var(--text-secondary, #525252);
    border: 1px solid var(--border, #e5e5e5);
    border-radius: 8px;
    font-size: 14px;
    cursor: pointer;
  }}
  .cleanup-skip:hover {{ background: var(--surface-hover, #f5f5f5); }}
</style>

<div class="cleanup-root">
  <div class="cleanup-header">
    <h2 class="cleanup-title">Какие конкуренты ({channel_label}) НЕ актуальны?</h2>
    <p class="cleanup-subtitle">
      Отметь сайты которые нужно удалить из таблицы. Они также добавятся в `.md` файл ниши
      чтобы при следующих прогонах автоматически отфильтровывались.
    </p>
  </div>

  <div class="cleanup-toolbar">
    <span class="cleanup-counter" id="counter">Отмечено: 0 из {total}</span>
    <span>
      <button onclick="selectAll(true)">Отметить все</button>
      &nbsp;·&nbsp;
      <button onclick="selectAll(false)">Снять все</button>
    </span>
  </div>

  <div class="cleanup-list" id="cleanupList">
    {items_html}
  </div>

  <button class="cleanup-submit" id="submitBtn" onclick="submitSelection()">
    Удалить выбранные
  </button>
  <button class="cleanup-skip" onclick="skipCleanup()">
    Всё актуально — ничего не удалять
  </button>
</div>

<script>
  const channel = {json.dumps(CHANNEL)};
  const niche = {json.dumps(NICHE)};
  const geo = {json.dumps(GEO)};
  const total = {total};
  const counterEl = document.getElementById('counter');
  const checkboxes = document.querySelectorAll('#cleanupList input[type=checkbox]');

  function updateCounter() {{
    const checked = Array.from(checkboxes).filter(cb => cb.checked).length;
    counterEl.textContent = `Отмечено: ${{checked}} из ${{total}}`;
  }}

  checkboxes.forEach(cb => cb.addEventListener('change', updateCounter));

  function selectAll(state) {{
    checkboxes.forEach(cb => {{ cb.checked = state; }});
    updateCounter();
  }}
  function submitSelection() {{
    const selected = Array.from(checkboxes).filter(cb => cb.checked).map(cb => cb.value);
    if (selected.length === 0) {{
      sendPrompt(`Cleanup для ${{niche}}-${{geo}} ${{channel}}: ничего не отмечено, оставь как есть`);
      return;
    }}
    const list = selected.map(s => `\`${{s}}\``).join(', ');
    sendPrompt(`Cleanup для ${{niche}}-${{geo}} ${{channel}}. Удали из таблицы строки: ${{list}}`);
  }}

  function skipCleanup() {{
    sendPrompt(`Cleanup для ${{niche}}-${{geo}} ${{channel}}: всё актуально, ничего не удаляй`);
  }}

  // Cowork widget рендерится в sandbox iframe — обычный <a target="_blank"> заблокирован.
  // Пробуем window.open, если popup blocked — fallback на sendPrompt чтобы Claude открыл через Chrome.
  function openExternal(event, url) {{
    event.preventDefault();
    event.stopPropagation();
    try {{
      const win = window.open(url, '_blank', 'noopener,noreferrer');
      if (!win || win.closed || typeof win.closed === 'undefined') {{
        // popup blocked → fallback
        sendPrompt(`Открой эту ссылку в браузере: ${{url}}`);
      }}
    }} catch (e) {{
      // sandbox blocked window.open → fallback на Claude
      sendPrompt(`Открой эту ссылку в браузере: ${{url}}`);
    }}
  }}

  updateCounter();
</script>
'''

print(widget_html)
