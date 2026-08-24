"""scripts/gen_icons.py — Genera iconos PWA para DistriBot (run-once).
Requiere: pip install Pillow
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR  = Path(__file__).parent.parent / "chatbot" / "web"
BG       = (11, 11, 15)       # #0b0b0f
FG       = (132, 232, 122)    # #84e87a
TEXT     = "DB"

def make_icon(size: int, path: Path) -> None:
    img  = Image.new("RGBA", (size, size), BG + (255,))
    draw = ImageDraw.Draw(img)

    # Intentar fuente bold; fallback a default
    font_size = int(size * 0.42)
    try:
        font = ImageFont.truetype("arialbd.ttf", font_size)
    except OSError:
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
        except OSError:
            font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), TEXT, font=font)
    tw   = bbox[2] - bbox[0]
    th   = bbox[3] - bbox[1]
    x    = (size - tw) // 2 - bbox[0]
    y    = (size - th) // 2 - bbox[1]
    draw.text((x, y), TEXT, fill=FG, font=font)
    img.save(path, "PNG")
    print(f"  OK {path} ({size}x{size})")

if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_icon(192, OUT_DIR / "icon-192.png")
    make_icon(512, OUT_DIR / "icon-512.png")
    print("Iconos generados.")
