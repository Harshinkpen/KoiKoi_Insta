"""@koikoi_builds "midnight" intro: phone lock screen 11:59 -> 12:00, a birthday notification drops in,
it gets tapped, zoom + flash -> "Opening <name>'s surprise…" loader.

Usage: python scripts/builds_midnight_intro.py <out_dir> <name> <from> [date_text] [hook]
Writes <out_dir>/intro.mp4 (silent, 1080x1920, 30 fps).
"""
import math, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, ease, bokeh_bg, FPS, W, H, PINK  # noqa: E402
from builds_qr_intro import loader_frame  # noqa: E402


def wallpaper():
    bg = bokeh_bg(21)
    return Image.alpha_composite(bg, Image.new("RGBA", (W, H), (0, 0, 0, 40)))


def notif(name, sender, k):
    w, h = W - 80, 250
    n = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(n)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 48, fill=(245, 236, 240, int(235 * k)))
    d.rounded_rectangle((34, 40, 124, 130), 24, fill=PINK)
    d.text((79, 85), "K", font=font(56, 800), fill="white", anchor="mm")
    d.text((150, 52), sender, font=font(42, 800), fill=(30, 20, 26))
    d.text((w - 40, 56), "now", font=font(34, 500), fill=(120, 110, 116), anchor="ra")
    l1 = f"Happy Birthday {name}"
    d.text((150, 108), l1, font=font(40, 500), fill=(40, 30, 36))
    e = emoji("1f382", 42)
    if e: n.alpha_composite(e, (int(156 + d.textlength(l1, font=font(40, 500))), 108))
    l2 = "Open this when you're alone"
    d.text((150, 162), l2, font=font(40, 500), fill=(40, 30, 36))
    e = emoji("1f48c", 42)
    if e: n.alpha_composite(e, (int(156 + d.textlength(l2, font=font(40, 500))), 162))
    if k < 1:
        n.putalpha(n.getchannel("A").point(lambda v: int(v * k)))
    return n


def lock_frame(wall, t, name, sender, date_text, hook):
    img = wall.copy()
    d = ImageDraw.Draw(img)
    # status bar
    d.text((80, 70), "12:00" if t >= 1.1 else "11:59", font=font(36, 700), fill="white", anchor="lm")
    d.rounded_rectangle((W - 170, 56, W - 90, 86), 9, outline="white", width=3)
    d.rounded_rectangle((W - 164, 62, W - 116, 80), 5, fill="white")
    # lock icon
    d.rounded_rectangle((W // 2 - 22, 190, W // 2 + 22, 226), 8, fill="white")
    d.arc((W // 2 - 16, 166, W // 2 + 16, 206), 180, 360, fill="white", width=6)
    d.text((W // 2, 330), date_text, font=font(46, 600), fill="white", anchor="mm")
    # big clock with a flip at 1.1s
    big = font(250, 700)
    if t < 1.1:
        clock, a = "11:59", 255
    else:
        clock, a = "12:00", int(255 * ease((t - 1.1) / 0.25))
    if 0.95 < t < 1.1:
        a = int(255 * (1 - (t - 0.95) / 0.15))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W // 2, 520), clock, font=big, fill=(255, 255, 255, a), anchor="mm")
    img.alpha_composite(layer)
    # notification drops in at 1.45s
    kn = ease((t - 1.45) / 0.3)
    if kn > 0:
        n = notif(name, sender, kn)
        img.alpha_composite(n, (40, int(760 - 120 * (1 - kn))))
        if t > 2.55:  # tap ripple
            r = int(40 + 80 * min(1, (t - 2.55) / 0.3))
            al = int(140 * max(0, 1 - (t - 2.55) / 0.35))
            rp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(rp).ellipse((W // 2 - r, 885 - r, W // 2 + r, 885 + r), fill=(255, 255, 255, al))
            img.alpha_composite(rp)
    # hook line at the bottom
    if hook:
        hk = ease(t / 0.4)
        f = font(50, 800)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        tw = ld.textlength(hook, font=f)
        ld.rounded_rectangle(((W - tw) / 2 - 40, 1500, (W + tw) / 2 + 40 + 70, 1610), 34, fill=(255, 255, 255, int(240 * hk)))
        ld.text(((W - tw) / 2, 1555), hook, font=f, fill=(25, 10, 20, int(255 * hk)), anchor="lm")
        img.alpha_composite(layer)
        e = emoji("1f382", 60)
        if e:
            e.putalpha(e.getchannel("A").point(lambda v: int(v * hk)))
            img.alpha_composite(e, (int((W + tw) / 2 + 12), 1525))
    # bottom handle
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((W // 2 - 140, H - 40, W // 2 + 140, H - 28), 6, fill=(255, 255, 255, 200))
    return img


def zoom(last, u, cy=885):
    z = 1 + 2.2 * (u ** 1.5)
    w, h = W / z, H / z
    top = min(max(0, cy - h / 2), H - h)
    box = (W / 2 - w / 2, top, W / 2 + w / 2, top + h)
    im = last.crop(tuple(int(v) for v in box)).resize((W, H), Image.LANCZOS)
    if u > 0.5:
        im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 240, int(255 * min(1, (u - .5) / .5)))))
    return im


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Kavya"
    sender = sys.argv[3] if len(sys.argv) > 3 else "Aditya"
    date_text = sys.argv[4] if len(sys.argv) > 4 else "Sunday, 6 December"
    hook = sys.argv[5] if len(sys.argv) > 5 else "POV: it's 12 am on her birthday"
    fr = out / "frames"; fr.mkdir(exist_ok=True)
    k = 0

    def save(im):
        nonlocal k
        im.convert("RGB").save(fr / f"{k:05d}.jpg", quality=92); k += 1

    wall = wallpaper()
    last = None
    for i in range(int(3.0 * FPS)):          # 0-3.0s lock screen
        last = lock_frame(wall, i / FPS, name, sender, date_text, hook); save(last)
    for i in range(int(0.45 * FPS)):         # tap -> zoom + flash
        save(zoom(last, i / (0.45 * FPS - 1)))
    dur = 1.2
    for i in range(int(dur * FPS)):          # loader
        save(loader_frame(i / FPS, dur, name))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(fr / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in fr.glob("*.jpg"):
        p.unlink()
    fr.rmdir()
    print("intro seconds:", k / FPS)


if __name__ == "__main__":
    main()
