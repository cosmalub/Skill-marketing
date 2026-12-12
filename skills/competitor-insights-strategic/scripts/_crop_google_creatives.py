#!/usr/bin/env python3
"""
Crop центрального preview-блока из PNG-скриншота Google Ads Transparency страницы.
DEPRECATED для основного flow — используется только как fallback если s-r/google-ads-transparency
вернул 0 image_url. В основном flow direct image_url работает лучше.

Также применяет общий resize (1280→600 width) + JPEG q80 для embed в dashboard.

Использование (single file):
    python3 _crop_google_creatives.py <input.png> <output.jpg> [--full-resize]

    --full-resize   режим без crop'а, только resize (для preview из s-r/google-ads-transparency)

Bulk режим:
    python3 _crop_google_creatives.py --bulk <input_dir> <output_dir>
"""
import sys
import os
from PIL import Image

# Iframe region heuristic (validated на 1280x800 viewport screenshot'е)
IFRAME_BOX_1280 = (320, 200, 960, 720)  # left, top, right, bottom для 1280-wide
TARGET_WIDTH = 600
JPEG_QUALITY = 80


def crop_iframe_region(img):
    """Кропает центральный preview-блок где Google рендерит ad iframe."""
    w, h = img.size
    if w == 1280:
        return img.crop(IFRAME_BOX_1280)
    # Scale box для других viewports
    scale = w / 1280
    box = tuple(int(v * scale) for v in IFRAME_BOX_1280)
    return img.crop(box)


def resize_and_save(img, out_path, target_width=TARGET_WIDTH, quality=JPEG_QUALITY):
    """Resize до target_width, save как JPEG."""
    w, h = img.size
    if w > target_width:
        new_h = int(h * target_width / w)
        img = img.resize((target_width, new_h), Image.LANCZOS)
    # Convert to RGB (некоторые PNG имеют alpha)
    if img.mode != "RGB":
        img = img.convert("RGB")
    img.save(out_path, "JPEG", quality=quality, optimize=True)


def process_file(input_path, output_path, full_resize=False):
    img = Image.open(input_path)
    if not full_resize:
        img = crop_iframe_region(img)
    resize_and_save(img, output_path)
    size_kb = os.path.getsize(output_path) // 1024
    return size_kb


def main():
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        sys.exit(1)

    if sys.argv[1] == "--bulk":
        if len(sys.argv) != 4:
            print("Usage: --bulk <input_dir> <output_dir>", file=sys.stderr)
            sys.exit(1)
        input_dir, output_dir = sys.argv[2], sys.argv[3]
        os.makedirs(output_dir, exist_ok=True)
        processed = 0
        for fname in os.listdir(input_dir):
            if not fname.lower().endswith((".png", ".jpg", ".jpeg")):
                continue
            in_path = os.path.join(input_dir, fname)
            out_name = os.path.splitext(fname)[0] + ".jpg"
            out_path = os.path.join(output_dir, out_name)
            try:
                size = process_file(in_path, out_path)
                print(f"  {fname} → {out_name} ({size} KB)")
                processed += 1
            except Exception as e:
                print(f"  FAILED {fname}: {e}", file=sys.stderr)
        print(f"\nProcessed {processed} files → {output_dir}")
        return

    # Single file mode
    full_resize = "--full-resize" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--full-resize"]
    if len(args) != 2:
        print("Usage: python3 _crop_google_creatives.py <input.png> <output.jpg> [--full-resize]",
              file=sys.stderr)
        sys.exit(1)
    in_path, out_path = args
    size = process_file(in_path, out_path, full_resize=full_resize)
    print(f"{in_path} → {out_path} ({size} KB)")


if __name__ == "__main__":
    main()
