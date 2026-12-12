#!/usr/bin/env python3
"""
Менеджер конфигурации для competitor-onboarding skill'а.

Хранит/обновляет niches/.config.json который содержит:
- mcp_status: dict с результатами health-check'ов
- apify_balance_usd: float — последняя проверка баланса
- netlify_team_slug: str — для Path A дашборда
- default_geo: str — опциональная default подсказка
- default_languages: list — опционально
- onboarding_date: ISO timestamp последнего успешного онбординга
- onboarding_version: int — для миграции при обновлении схемы

Использование:
    python3 _save_config.py read                  # читать всё (returns JSON)
    python3 _save_config.py get <key>             # читать одно поле
    python3 _save_config.py set <key> <value>     # установить одно поле (JSON-serializable)
    python3 _save_config.py update <json>         # merge JSON-объекта в config
    python3 _save_config.py check                 # вернёт exit 0 если config есть и валиден, 1 иначе
    python3 _save_config.py status                # human-readable summary

Примеры:
    python3 _save_config.py set netlify_team_slug "my-team"
    python3 _save_config.py update '{"mcp_status":{"apify":"ok","netlify":"missing"}}'
    python3 _save_config.py check && echo "config ok" || echo "need onboarding"
"""
import sys
import os
import json
from datetime import datetime, timezone

CONFIG_PATH = "niches/.config.json"
ONBOARDING_VERSION = 1


def ensure_dir():
    os.makedirs("niches", exist_ok=True)


def load():
    if not os.path.exists(CONFIG_PATH):
        return None
    try:
        return json.load(open(CONFIG_PATH, encoding='utf-8'))
    except (json.JSONDecodeError, OSError) as e:
        print(f"WARN: config file corrupted ({e}), returning None", file=sys.stderr)
        return None


def save(cfg):
    ensure_dir()
    # Atomic write через tmp + rename
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(tmp, CONFIG_PATH)


def is_valid(cfg):
    """Проверка минимальной валидности config'а."""
    if not isinstance(cfg, dict):
        return False
    required = ["onboarding_date", "onboarding_version", "mcp_status"]
    return all(k in cfg for k in required)


def cmd_read():
    cfg = load() or {}
    print(json.dumps(cfg, ensure_ascii=False, indent=2))


def cmd_get(key):
    cfg = load() or {}
    val = cfg.get(key)
    if val is None:
        sys.exit(2)
    if isinstance(val, (dict, list)):
        print(json.dumps(val, ensure_ascii=False))
    else:
        print(val)


def cmd_set(key, value):
    cfg = load() or {}
    # Try to parse value as JSON; fall back to plain string
    try:
        parsed = json.loads(value)
    except (json.JSONDecodeError, ValueError):
        parsed = value
    cfg[key] = parsed
    # Auto-update bookkeeping
    cfg.setdefault("onboarding_version", ONBOARDING_VERSION)
    if key in ("mcp_status",):
        cfg["onboarding_date"] = datetime.now(timezone.utc).isoformat()
    save(cfg)
    print(f"set {key} = {value}")


def cmd_update(json_str):
    cfg = load() or {}
    try:
        delta = json.loads(json_str)
    except json.JSONDecodeError as e:
        print(f"ERROR: invalid JSON: {e}", file=sys.stderr)
        sys.exit(2)
    if not isinstance(delta, dict):
        print("ERROR: update payload must be a JSON object", file=sys.stderr)
        sys.exit(2)
    # Deep-merge top-level keys (mcp_status nested merge)
    for k, v in delta.items():
        if k == "mcp_status" and isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    cfg.setdefault("onboarding_version", ONBOARDING_VERSION)
    cfg["onboarding_date"] = datetime.now(timezone.utc).isoformat()
    save(cfg)
    print(f"updated {len(delta)} keys")


def cmd_check():
    cfg = load()
    if cfg is None or not is_valid(cfg):
        sys.exit(1)
    # Version check
    if cfg.get("onboarding_version", 0) < ONBOARDING_VERSION:
        print(f"WARN: config version {cfg.get('onboarding_version')} < {ONBOARDING_VERSION}, suggest re-onboarding", file=sys.stderr)
        sys.exit(1)
    # Required MCP status
    mcp = cfg.get("mcp_status", {})
    if mcp.get("apify") != "ok":
        print("WARN: Apify MCP не в статусе 'ok'", file=sys.stderr)
        sys.exit(1)
    sys.exit(0)


def cmd_status():
    cfg = load()
    if cfg is None:
        print("❌ Config не найден. Запусти competitor-onboarding skill.")
        sys.exit(1)
    if not is_valid(cfg):
        print("⚠️ Config повреждён или incomplete. Перезапусти onboarding.")
        sys.exit(1)

    print(f"📅 Onboarding date: {cfg.get('onboarding_date', '?')}")
    print(f"🔖 Version: {cfg.get('onboarding_version', '?')}")
    print()
    print("=== MCP Status ===")
    mcp = cfg.get("mcp_status", {})
    for name, status in sorted(mcp.items()):
        icon = "✅" if status == "ok" else "⚠️" if status == "missing" else "❌"
        print(f"  {icon} {name}: {status}")
    print()
    print("=== Defaults ===")
    print(f"  Netlify team: {cfg.get('netlify_team_slug', '(не указан)')}")
    print(f"  Apify balance (last check): ${cfg.get('apify_balance_usd', '?')}")
    print(f"  Default Geo: {cfg.get('default_geo', '(не указан)')}")
    print(f"  Default Languages: {cfg.get('default_languages', '(не указаны)')}")


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "read":
        cmd_read()
    elif cmd == "get" and len(sys.argv) >= 3:
        cmd_get(sys.argv[2])
    elif cmd == "set" and len(sys.argv) >= 4:
        cmd_set(sys.argv[2], sys.argv[3])
    elif cmd == "update" and len(sys.argv) >= 3:
        cmd_update(sys.argv[2])
    elif cmd == "check":
        cmd_check()
    elif cmd == "status":
        cmd_status()
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
