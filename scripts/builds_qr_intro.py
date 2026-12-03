"""@koikoi_builds "QR chat" intro: chat card (birthday ask -> reply -> QR "Scan me") -> zoom into QR -> loading bar.

Usage: python scripts/builds_qr_intro.py <out_dir> <name> [qr_url]
Writes <out_dir>/intro.mp4 (silent, 1080x1920, 30 fps). Koi Koi colours, our own wording; QR opens the real Koi Koi page.
"""
import math, subprocess, sys
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, ease, bokeh_bg, FPS, W, H, PINK, CREAM  # noqa: E402

PLUM_D = (40, 10, 30)
CARD = (70, 320, W - 70, 1530)                 # rounded chat card
IN_BG, OUT_A, OUT_B = (72, 40, 62), (255, 79, 139), (255, 128, 92)


def avatar(size, letter):
    a = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(a)
    for i in range(size):
        t = i / size
        d.line([(0, i), (size, i)], fill=(255, int(150 - 40 * t), int(120 + 60 * t), 255))
    m = Image.new("L", (size, size), 0); ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255)
    a.putalpha(m)
    ImageDraw.Draw(a).text((size / 2, size / 2), letter, font=font(int(size * .48), 800), fill="white", anchor="mm")
    return a


def grad(w, h, r, a, b):
    g = Image.new("RGBA", (w, h)); gd = ImageDraw.Draw(g)
    for x in range(w):
        t = x / max(1, w - 1)
        gd.line([(x, 0), (x, h)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    g.putalpha(m)
    return g


def qr_card(url, size=470):
    q = qrcode.QRCode(border=1, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url); q.make(fit=True)
    qi = q.make_image(fill_color=(60, 14, 44), back_color="white").convert("RGBA").resize((size - 120, size - 120), Image.NEAREST)
    c = Image.new("RGBA", (size, size + 70), (0, 0, 0, 0))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, size - 1, size + 69), 44, fill=(255, 246, 240, 255))
    c.alpha_composite(qi, (60, 40))
    # ribbon
    d.polygon([(10, size - 40), (60, size - 60), (60, size + 20), (10, size + 10)], fill=(200, 50, 105))
    d.polygon([(size - 10, size - 40), (size - 60, size - 60), (size - 60, size + 20), (size - 10, size + 10)], fill=(200, 50, 105))
    d.rounded_rectangle((50, size - 70, size - 50, size + 10), 16, fill=PINK)
    sf = font(50, 800)
    tw = d.textlength("Scan me", font=sf)
    x0 = (size - tw - 56) / 2
    d.text((x0, size - 30), "Scan me", font=sf, fill="white", anchor="lm")
    e = emoji("1f48c", 44)
    if e:
        c.alpha_composite(e, (int(x0 + tw + 12), size - 52))
    return c


def chat_frame(bg, t, name, qr):
    img = bg.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.rounded_rectangle(CARD, 64, fill=(36, 12, 30, 225), outline=(255, 120, 170, 90), width=3)
    img.alpha_composite(layer); d = ImageDraw.Draw(img)
    d.text((W // 2, 390), "Today 11:58 pm", font=font(34, 600), fill=(210, 180, 200), anchor="mm")
    f = font(46, 600)
    y = 450
    # 1) typing dots, then her message
    k1 = ease((t - 0.6) / 0.18)
    if 0.1 < t < 0.6:
        d.rounded_rectangle((200, y, 380, y + 100), 50, fill=IN_BG)
        for i in range(3):
            ph = (t * 3 - i * .25) % 1; r = 11 + 4 * max(0, math.sin(ph * math.pi)); c = 160 + int(90 * max(0, math.sin(ph * math.pi)))
            d.ellipse((250 + i * 40 - r, y + 50 - r, 250 + i * 40 + r, y + 50 + r), fill=(c, c, c))
        img.alpha_composite(avatar(80, name[0]), (100, y + 12))
    elif k1 > 0:
        lines = ["It's my birthday…", "where's my gift?"]
        bw = int(max(d.textlength(s, font=f) for s in lines)) + 150
        d.rounded_rectangle((200, y, 200 + bw, y + 170), 52, fill=IN_BG + (int(255 * k1),))
        if k1 > .4:
            d.text((240, y + 30), lines[0], font=f, fill="white"); d.text((240, y + 92), lines[1], font=f, fill="white")
            e = emoji("1f381", 54)
            if e: img.alpha_composite(e, (int(240 + d.textlength(lines[1], font=f) + 12), y + 92))
        img.alpha_composite(avatar(80, name[0]), (100, y + 82))
    y += 210
    # 2) my reply
    k2 = ease((t - 1.45) / 0.18)
    if k2 > 0:
        txt = "I made you something"
        bw = int(d.textlength(txt, font=f)) + 140
        g = grad(bw, 108, 54, OUT_A, OUT_B); g.putalpha(g.getchannel("A").point(lambda v: int(v * k2)))
        img.alpha_composite(g, (W - 110 - bw, y))
        if k2 > .4:
            d.text((W - 110 - bw + 40, y + 54), txt, font=f, fill="white", anchor="lm")
            e = emoji("1f48c", 54)
            if e: img.alpha_composite(e, (int(W - 110 - bw + 48 + d.textlength(txt, font=f)), y + 27))
    y += 140
    # 3) QR image bubble pops in
    k3 = ease((t - 2.15) / 0.25)
    if k3 > 0:
        sc = 0.7 + 0.3 * k3
        q = qr.resize((int(qr.width * sc), int(qr.height * sc)), Image.LANCZOS)
        q.putalpha(q.getchannel("A").point(lambda v: int(v * k3)))
        img.alpha_composite(q, (W - 110 - q.width, y))
        if t > 2.8:
            d.text((W - 115, y + q.height + 26), "Seen", font=font(30, 500), fill=(200, 170, 190), anchor="rm")
    # message bar
    d.rounded_rectangle((110, 1410, W - 110, 1500), 45, fill=(55, 22, 46))
    d.ellipse((124, 1420, 194, 1490), fill=PINK)
    d.rounded_rectangle((143, 1441, 175, 1469), 6, outline="white", width=4)
    d.text((216, 1455), "Message…", font=font(40, 500), fill=(190, 160, 180), anchor="lm")
    return img


def zoom_frame(last, u, qr_box):
    """Zoom into the QR card, then flash to white."""
    x0, y0, x1, y1 = qr_box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    z = 1 + 2.4 * (u ** 1.6)
    w, h = W / z, H / z
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    im = last.crop(tuple(int(v) for v in box)).resize((W, H), Image.LANCZOS)
    if u > 0.55:
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 240, int(255 * min(1, (u - .55) / .45)))))
    return im


def loader_frame(t, dur, name):
    img = Image.new("RGBA", (W, H), (255, 246, 240, 255))
    soft = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(soft)
    for (x, y, r, c) in ((180, 300, 220, (255, 170, 200, 90)), (900, 1600, 260, (255, 200, 150, 80)), (850, 500, 160, (255, 140, 180, 60))):
        sd.ellipse((x - r, y - r, x + r, y + r), fill=c)
    img.alpha_composite(soft.filter(ImageFilter.GaussianBlur(60)))
    d = ImageDraw.Draw(img)
    e = emoji("1f382", 150)
    bob = int(10 * math.sin(t * 6))
    if e: img.alpha_composite(e, (W // 2 - 75, 760 + bob))
    d.text((W // 2, 990), f"Opening {name}'s surprise…", font=font(50, 700), fill=(120, 40, 80), anchor="mm")
    p = ease(t / (dur * 0.9))
    d.rounded_rectangle((290, 1060, W - 290, 1084), 12, fill=(255, 220, 232))
    d.rounded_rectangle((290, 1060, 290 + int((W - 580) * max(0.04, p)), 1084), 12, fill=PINK)
    d.text((W // 2, 1130), f"{int(p * 100)}%", font=font(34, 600), fill=(180, 110, 140), anchor="mm")
    return img


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Ananya"
    url = sys.argv[3] if len(sys.argv) > 3 else "https://koikoiapp.com/birthday?utm_source=koikoi_builds_qr&utm_campaign=inhouse_insta"
    fr = out / "frames"; fr.mkdir(exist_ok=True)
    k = 0

    def save(im):
        nonlocal k
        im.convert("RGB").save(fr / f"{k:05d}.jpg", quality=92); k += 1

    bg = Image.alpha_composite(bokeh_bg(5), Image.new("RGBA", (W, H), (0, 0, 0, 60)))
    qr = qr_card(url)
    last = None
    for i in range(int(3.5 * FPS)):              # 0-3.5s chat
        last = chat_frame(bg, i / FPS, name, qr); save(last)
    qr_box = (W - 110 - qr.width, 800, W - 110, 800 + qr.height)
    for i in range(int(0.5 * FPS)):              # 3.5-4.0s zoom into the QR
        save(zoom_frame(last, i / (0.5 * FPS - 1), qr_box))
    dur = 1.8
    for i in range(int(dur * FPS)):              # 4.0-5.8s loading bar
        save(loader_frame(i / FPS, dur, name))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(fr / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in fr.glob("*.jpg"):
        p.unlink()
    fr.rmdir()
    print("intro seconds:", k / FPS)


if __name__ == "__main__":
    main()
