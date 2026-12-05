"""Short DM-chat opening for laptop reels (the receiver's point of view, like the top competitor reels).

    python scripts/chat_intro.py OUT.mp4 --sender "Kabir" --lines "babyy 🥺" "i made something for you…" \
        --card-title "For Riya 🎂" --card-url "koikoiapp.com/p/2at2avmv" [--size 1280x800] [--secs 1.9]

Renders a dark Instagram-DM style screen where the messages pop in one by one, ending on a link
preview card. The output has the same size as the card recording, so it can be joined in front of it.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_laptop_reel import font, text_with_emoji  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--sender", default="Kabir")
ap.add_argument("--lines", nargs="+", default=["babyy 🥺", "i made something for you…"])
ap.add_argument("--card-title", default="For you 🎂")
ap.add_argument("--card-url", default="koikoiapp.com")
ap.add_argument("--size", default="1280x800")
ap.add_argument("--secs", type=float, default=1.9)
a = ap.parse_args()

W, H = (int(v) for v in a.size.split("x"))
S = H / 800                      # layout is designed for 800px tall
BG = (12, 12, 14)
BUBBLE = (38, 38, 42)
FPS = 30


def r(v):
    return int(v * S)


def bubble(text):
    f = font("Inter.ttf", r(30), 500)
    t = text_with_emoji(text, f, "white", r(32))
    pad_x, pad_y = r(26), r(16)
    b = Image.new("RGBA", (t.width + 2 * pad_x, t.height + 2 * pad_y), (0, 0, 0, 0))
    ImageDraw.Draw(b).rounded_rectangle([0, 0, b.width - 1, b.height - 1], radius=r(30), fill=BUBBLE)
    b.alpha_composite(t, (pad_x, pad_y))
    return b


def link_card():
    w, h = r(470), r(300)
    c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r(26), fill=BUBBLE)
    # preview image area: pink gradient tile with a gift
    top = Image.new("RGBA", (w, r(190)), (0, 0, 0, 0))
    td = ImageDraw.Draw(top)
    for y in range(top.height):
        k = y / top.height
        td.line([(0, y), (w, y)], fill=(int(236 - 40 * k), int(72 - 20 * k), int(153 - 30 * k), 255))
    mask = Image.new("L", top.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, top.height + r(30)], radius=r(26), fill=255)
    gift = text_with_emoji("🎁", font("Inter.ttf", r(90)), "white", r(96))
    top.alpha_composite(gift, ((w - gift.width) // 2, (top.height - gift.height) // 2))
    c.paste(top, (0, 0), mask)
    title = text_with_emoji(a.card_title, font("Inter.ttf", r(28), 700), "white", r(30))
    c.alpha_composite(title, (r(22), r(206)))
    url = text_with_emoji(a.card_url, font("Inter.ttf", r(22), 400), (170, 170, 178), r(22))
    c.alpha_composite(url, (r(22), r(250)))
    return c


def header(base):
    d = ImageDraw.Draw(base)
    d.rectangle([0, 0, W, r(92)], fill=(18, 18, 20))
    cx, cy, rad = r(70), r(46), r(26)
    for i in range(rad, 0, -1):             # gradient avatar ring
        k = i / rad
        d.ellipse([cx - i, cy - i, cx + i, cy + i], fill=(int(250 * k + 120 * (1 - k)), int(80 * k), int(160 + 60 * (1 - k))))
    d.ellipse([cx - r(22), cy - r(22), cx + r(22), cy + r(22)], fill=(60, 60, 66))
    ini = font("Inter.ttf", r(24), 700)
    d.text((cx, cy), a.sender[:1].upper(), font=ini, fill="white", anchor="mm")
    name = text_with_emoji(a.sender + " 💕", font("Inter.ttf", r(28), 700), "white", r(28))
    base.alpha_composite(name, (r(112), r(26)))
    for k in (-1, 0, 1):                    # "more" dots
        d.ellipse([W - r(60) + k * r(12) - r(3), cy - r(3), W - r(60) + k * r(12) + r(3), cy + r(3)], fill=(200, 200, 205))


items = [bubble(t) for t in a.lines] + [link_card()]
x0, y = W // 2 - r(330), r(130)
slots = []
for it in items:
    slots.append((x0, y))
    y += it.height + r(18)
# stagger: first message at 0.1s, then every ~0.35s, card last
appear = [0.1 + i * min(0.38, (a.secs - 0.6) / max(1, len(items))) for i in range(len(items))]

tmp = Path(tempfile.mkdtemp())
n = int(a.secs * FPS)
for fi in range(n):
    t = fi / FPS
    frame = Image.new("RGBA", (W, H), BG)
    header(frame)
    for it, (x, yy), t0 in zip(items, slots, appear):
        if t < t0:
            continue
        k = min(1.0, (t - t0) / 0.14)          # quick pop-in: scale + slide up
        sc = 0.85 + 0.15 * k
        im = it.resize((max(1, int(it.width * sc)), max(1, int(it.height * sc))))
        frame.alpha_composite(im, (x, int(yy + (1 - k) * r(18))))
    frame.convert("RGB").save(tmp / f"f{fi:04d}.png")

subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", str(FPS), "-i", str(tmp / "f%04d.png"),
                "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", a.out], check=True)
print(f"wrote {a.out} ({a.secs}s, {W}x{H})")
