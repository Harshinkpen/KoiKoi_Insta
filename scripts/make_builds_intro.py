"""@koikoi_builds intro: chat-bubble hook -> code flash -> "making it" loader (1080x1920, 30 fps).

Usage: python scripts/make_builds_intro.py <out_dir> <name> [hook.json]
Writes <out_dir>/intro.mp4 (silent). The card recording is appended afterwards by make_builds_reel.py.
Design follows the Koi Koi birthday card: deep plum background, pink accents, cream text.
"""
import json, math, random, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H, FPS = 1080, 1920, 30
PLUM, PLUM2 = (34, 10, 26), (58, 16, 40)
PINK, PINK2 = (255, 79, 139), (255, 140, 180)
CREAM = (255, 244, 236)
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def font(size, weight=600, name="PlusJakartaSans.ttf"):
    f = ImageFont.truetype(str(FONTS / name), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def emoji(cp, size):
    p = ROOT / "assets" / "emoji" / f"{cp}.png"
    return Image.open(p).convert("RGBA").resize((size, size), Image.LANCZOS) if p.exists() else None


def bokeh_bg(seed=7):
    random.seed(seed)
    img = Image.new("RGB", (W, H), PLUM)
    d = ImageDraw.Draw(img)
    for y in range(H):  # soft vertical gradient
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(PLUM[i] + (PLUM2[i] - PLUM[i]) * math.sin(t * math.pi)) for i in range(3)))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    for _ in range(46):
        x, y, r = random.randint(0, W), random.randint(0, H), random.randint(30, 140)
        col = random.choice([(255, 90, 150), (255, 170, 120), (255, 120, 190), (255, 210, 150)])
        g.ellipse([x - r, y - r, x + r, y + r], fill=col + (random.randint(35, 90),))
    glow = glow.filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    dark = Image.new("RGBA", (W, H), (20, 5, 15, 110))
    return Image.alpha_composite(img, dark)


def rounded(d, box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def text_with_emoji(base, xy, text, f, fill, emo=None, esize=None):
    d = ImageDraw.Draw(base)
    d.text(xy, text, font=f, fill=fill)
    if emo:
        w = d.textlength(text, font=f)
        e = emoji(emo, esize or f.size)
        if e:
            base.alpha_composite(e, (int(xy[0] + w + 8), int(xy[1] + (f.size - e.size[1]) * 0.55)))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def chat_frame(bg, t, lines):
    """lines: [(text, emoji_cp, side, appear_at)] side: 'in' | 'reply'."""
    img = bg.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    panel = (70, 560, W - 70, 1060)
    a0 = ease(t / 0.35)
    rounded(d, panel, 56, (64, 18, 44, int(225 * a0)), outline=(255, 120, 170, int(120 * a0)), width=3)
    f = font(52, 650)
    y = 610
    for text, cp, side, at in lines:
        k = ease((t - at) / 0.28)
        if k <= 0:
            if side == "reply":  # empty input bar while waiting
                rounded(d, (100, 900, W - 100, 1020), 60, (255, 255, 255, int(30 * a0)))
            continue
        dy = int((1 - k) * 30)
        if side == "in":
            tw = d.textlength(text, font=f) + (62 if cp else 0)
            box = (190, y + dy, 190 + tw + 64, y + dy + 104)
            rounded(d, box, 48, (255, 226, 237, int(240 * k)))
            if side == "in" and y == 610:
                d.ellipse((100, y + dy + 12, 172, y + dy + 84), fill=PINK + (int(255 * k),))
                d.text((136, y + dy + 48), "P", font=font(40, 800), fill=(255, 255, 255, int(255 * k)), anchor="mm")
            img.alpha_composite(layer); layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
            if k > 0.5:
                text_with_emoji(img, (box[0] + 32, box[1] + 22), text, f, (40, 12, 30), cp, 56)
            y += 130
        else:
            box = (100, 900 + dy, W - 100, 1020 + dy)
            rounded(d, box, 60, PINK + (int(255 * k),))
            img.alpha_composite(layer); layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
            if k > 0.5:
                text_with_emoji(img, (box[0] + 48, box[1] + 34), text, font(48, 700), (255, 255, 255), cp, 54)
    img.alpha_composite(layer)
    return img


CODE = [
    ("// koi koi · birthday surprise", (120, 140, 160)),
    ("const card = createCard({", (230, 230, 240)),
    ('  for: "{name}",', (255, 170, 200)),
    ('  scenes: ["unwrap", "cake", "balloons",', (255, 210, 150)),
    ('           "photos", "letter"],', (255, 210, 150)),
    ('  music: "her favourite song",', (160, 220, 180)),
    ("  photos: ourMemories,", (160, 200, 255)),
    ('  letter: "Happy birthday, {name}... 💌"', (255, 170, 200)),
    ("});", (230, 230, 240)),
    ("", None),
    ("card.balloons.onPop((i) => {", (230, 230, 240)),
    ("  showReason(reasons[i]);", (160, 200, 255)),
    ("  confetti({ colors: koiPink });", (255, 140, 180)),
    ("});", (230, 230, 240)),
    ("", None),
    ("send(card, { to: \"{name}\" }); // 🎂", (255, 210, 150)),
]


def code_frame(t, name, scroll=0):
    img = Image.new("RGBA", (W, H), (24, 18, 28, 255))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(MONO, 44)
    lines = [(s.replace("{name}", name), c) for s, c in CODE]
    total = sum(len(s) for s, _ in lines)
    shown = int(total * min(1, t))
    y = 200 - scroll
    for n, (s, c) in enumerate(lines):
        d.text((30, y), f"{n + 1:>2}", font=f, fill=(90, 80, 100))
        part = s[:max(0, shown)]
        shown -= len(s)
        if c and part:
            d.text((110, y), part.replace("💌", "").replace("🎂", ""), font=f, fill=c)
        if 0 <= shown < 0 or (shown < 0 and len(part) < len(s) and part):
            cx = 110 + d.textlength(part, font=f)
            d.rectangle((cx + 2, y + 2, cx + 6, y + 44), fill=PINK)
        y += 84
    d.rectangle((0, 0, W, 120), fill=(38, 28, 44))
    for i, c in enumerate([(255, 95, 87), (255, 189, 46), (40, 200, 64)]):
        d.ellipse((36 + i * 46, 44, 64 + i * 46, 72), fill=c)
    d.text((220, 40), "BirthdayCard.jsx", font=font(36, 600), fill=(220, 210, 230))
    return img


def loader_frame(t, name):
    img = bokeh_bg(11)
    d = ImageDraw.Draw(img)
    n = 3 - int(t / 0.5)
    n = max(1, n)
    cx, cy, r = W // 2, 840, 150
    d.ellipse((cx - r - 18, cy - r - 18, cx + r + 18, cy + r + 18), outline=(255, 79, 139, 70), width=16)
    sweep = (t % 0.5) / 0.5 * 360
    d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + sweep, fill=PINK, width=14)
    d.text((cx, cy), str(n), font=font(170, 800, "Calistoga-Regular.ttf"), fill=CREAM, anchor="mm")
    d.text((cx, 1110), f"Making something just for {name}…", font=font(52, 650), fill=PINK2, anchor="mm")
    return img


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Priya"
    cfg = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else {}
    lines = cfg.get("chat") or [
        ["It's my birthday today", "1f382", "in", 0.25],
        ["Where's my gift??", "1f440", "in", 0.85],
        ["Wait na… your surprise is loading", "1f48c", "reply", 1.55],
    ]
    frames = out / "frames"; frames.mkdir(exist_ok=True)
    bg = bokeh_bg()
    k = 0
    def save(im):
        nonlocal k
        im.convert("RGB").save(frames / f"{k:05d}.jpg", quality=92); k += 1
    for i in range(int(3.0 * FPS)):                       # 0-3.0s chat hook
        save(chat_frame(bg, i / FPS, lines))
    for i in range(int(0.9 * FPS)):                       # 3.0-3.9s code typing
        save(code_frame(0.15 + i / (0.9 * FPS) * 0.55, name))
    for i in range(int(0.8 * FPS)):                       # 3.9-4.7s code, scrolled, finishing
        save(code_frame(0.7 + i / (0.8 * FPS) * 0.3, name, scroll=260))
    for i in range(int(1.5 * FPS)):                       # 4.7-6.2s 3-2-1 loader
        save(loader_frame(i / FPS, name))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in frames.glob("*.jpg"):
        p.unlink()
    frames.rmdir()
    print("intro frames:", k, "seconds:", k / FPS)


if __name__ == "__main__":
    main()
