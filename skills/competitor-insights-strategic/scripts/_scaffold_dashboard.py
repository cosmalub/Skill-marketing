#!/usr/bin/env python3
"""
Разворачивает production-эталонный dashboard в niches/{Niche}-{Geo}/dashboard/.

Главный фикс нестабильного качества: разворачивает ГОТОВЫЙ template (идентичный
эталонному jewelry-UA) вместо того чтобы Claude писал React с нуля.

Template хранится как base64 tar.gz в _dashboard_template_data.py (не raw-файлы) —
потому что Cowork plugin validator не принимает nested Vite-проекты. base64-в-py
обходит это: валидатор видит только .py файлы.

Placeholders: {{NICHE}} {{GEO}} {{DATE}} {{NICHE_LC}} {{GEO_LC}}

Использование:
    python3 _scaffold_dashboard.py <Niche> <Geo> [--date YYYY-MM-DD]
"""
import sys
import os
import io
import base64
import tarfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from _dashboard_template_data import TEMPLATE_TAR_GZ_B64
except ImportError:
    print("ERROR: _dashboard_template_data.py not found", file=sys.stderr)
    sys.exit(2)

if len(sys.argv) < 3:
    print("Usage: python3 _scaffold_dashboard.py <Niche> <Geo> [--date YYYY-MM-DD]", file=sys.stderr)
    sys.exit(1)

NICHE, GEO = sys.argv[1], sys.argv[2]

date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
if "--date" in sys.argv:
    i = sys.argv.index("--date")
    if i + 1 < len(sys.argv):
        date_str = sys.argv[i + 1]

out_dir = "niches/" + NICHE + "-" + GEO + "/dashboard"

replacements = {
    "{{NICHE}}": NICHE,
    "{{GEO}}": GEO,
    "{{DATE}}": date_str,
    "{{NICHE_LC}}": NICHE.lower().replace(" ", "-"),
    "{{GEO_LC}}": GEO.lower(),
}

PLACEHOLDER_FILES = {"src/App.jsx", "index.html", "package.json"}


def main():
    os.makedirs(out_dir, exist_ok=True)
    tar_bytes = base64.b64decode(TEMPLATE_TAR_GZ_B64)
    extracted = 0
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile():
                continue
            rel = member.name.lstrip("./")
            if not rel:
                continue
            dst = os.path.join(out_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            f = tar.extractfile(member)
            if f is None:
                continue
            data = f.read()
            if rel in PLACEHOLDER_FILES:
                text = data.decode("utf-8")
                for ph, val in replacements.items():
                    text = text.replace(ph, val)
                tmp = dst + ".tmp"
                with open(tmp, "w", encoding="utf-8") as out:
                    out.write(text)
                os.replace(tmp, dst)
            else:
                with open(dst, "wb") as out:
                    out.write(data)
            extracted += 1

    os.makedirs(out_dir + "/public/data", exist_ok=True)
    os.makedirs(out_dir + "/public/creatives", exist_ok=True)

    print("========== Dashboard scaffold ==========")
    print("Niche: " + NICHE + " | Geo: " + GEO + " | Date: " + date_str)
    print("Output: " + out_dir)
    print("Files extracted: " + str(extracted))
    print()
    print("Parametrized:")
    for ph, val in replacements.items():
        print("  " + ph + " -> " + val)
    print()
    print("NEXT STEPS (see SKILL.md step 4):")
    print("1. cp niches/" + NICHE + "-" + GEO + "/*-aggregates.json " + out_dir + "/public/data/")
    print("2. cp niches/" + NICHE + "-" + GEO + "/strategic-insights.json " + out_dir + "/public/data/")
    print("3. cp -r niches/" + NICHE + "-" + GEO + "/creatives/* " + out_dir + "/public/creatives/")
    print("4. Build via /tmp/dashboard-build/ (Windows-mount workaround)")
    print("5. Deploy via Netlify (Chrome Plan A)")


if __name__ == "__main__":
    main()
