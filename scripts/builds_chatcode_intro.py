"""@koikoi_builds "chat -> code" intro: chat card (2 messages from her, reply typed in the bar and sent) ->
3 fast code cuts -> "Preparing something for <name>…" loader.

Usage: python scripts/builds_chatcode_intro.py <out_dir> <name> <from>
Writes <out_dir>/intro.mp4 (silent, 1080x1920, 30 fps).
"""
import subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, ease, bokeh_bg, FPS, W, H, PINK  # noqa: E402
from builds_qr_intro import avatar, grad, IN_BG, OUT_A, OUT_B, loader_frame  # noqa: E402
from builds_intro_v2 import CODE_A, CODE_B  # noqa: E402
from builds_pov_intro import CODE_C, flash  # noqa: E402
import code_clip  # noqa: E402

CARD = (70, 560, W - 70, 1360)
MSGS = [("My birthday is coming", "1f97a", 0.35), ("What are you planning for me?", "1f914", 0.95)]
REPLY = ("You'll find out soon, madam ji", "1f48c")


def chat_frame(bg, t, name):
    img = bg.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    a0 = ease(t / 0.3)
    d.rounded_rectangle(CARD, 60, fill=(36, 12, 30, int(230 * a0)), outline=(255, 120, 170, int(90 * a0)), width=3)
    img.alpha_composite(layer); d = ImageDraw.Draw(img)
    f = font(46, 600)
    y = 620
    for i, (txt, cp, at) in enumerate(MSGS):
        k = ease((t - at) / 0.2)
        if k <= 0:
            continue
        bw = int(d.textlength(txt, font=f)) + (66 if cp else 0) + 80
        d.rounded_rectangle((200, y, 200 + bw, y + 104), 52, fill=IN_BG + (int(255 * k),))
        if k > .4:
            d.text((240, y + 52), txt, font=f, fill="white", anchor="lm")
            e = emoji(cp, 52)
            if e: img.alpha_composite(e, (int(244 + d.textlength(txt, font=f) + 8), y + 26))
        if i == len(MSGS) - 1:
            img.alpha_composite(avatar(80, name[0]), (100, y + 12))
        y += 124
    # reply: typed into the bar 1.5-2.4s, sent at 2.5s
    sent = ease((t - 2.5) / 0.18)
    txt, cp = REPLY
    if sent > 0:
        bw = int(d.textlength(txt, font=f)) + 66 + 90
        g = grad(bw, 104, 52, OUT_A, OUT_B); g.putalpha(g.getchannel("A").point(lambda v: int(v * sent)))
        img.alpha_composite(g, (W - 110 - bw, y + 20))
        if sent > .4:
            d.text((W - 110 - bw + 44, y + 72), txt, font=f, fill="white", anchor="lm")
            e = emoji(cp, 52)
            if e: img.alpha_composite(e, (int(W - 110 - bw + 50 + d.textlength(txt, font=f)), y + 46))
    # message bar
    d.rounded_rectangle((110, 1240, W - 110, 1330), 45, fill=(55, 22, 46))
    d.ellipse((124, 1250, 194, 1320), fill=PINK)
    d.rounded_rectangle((143, 1271, 175, 1299), 6, outline="white", width=4)
    if 1.5 < t < 2.5:
        n = int(len(txt) * ease((t - 1.5) / 0.85))
        typed = txt[:n]
        fb = font(40, 500)
        d.text((216, 1285), typed, font=fb, fill="white", anchor="lm")
        cx = 216 + d.textlength(typed, font=fb) + 4
        if int(t * 5) % 2 == 0:
            d.rectangle((cx, 1262, cx + 4, 1308), fill=PINK)
        d.ellipse((W - 200, 1252, W - 126, 1318), fill=PINK)                  # send button
        d.polygon([(W - 178, 1268), (W - 140, 1285), (W - 178, 1302), (W - 170, 1285)], fill="white")
    else:
        d.text((216, 1285), "Message…", font=font(40, 500), fill=(190, 160, 180), anchor="lm")
    return img


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Sneha"
    sender = sys.argv[3] if len(sys.argv) > 3 else "Arjun"
    fr = out / "frames"; fr.mkdir(exist_ok=True)
    k = 0

    def save(im):
        nonlocal k
        im.convert("RGB").save(fr / f"{k:05d}.jpg", quality=92); k += 1

    bg = Image.alpha_composite(bokeh_bg(9), Image.new("RGBA", (W, H), (0, 0, 0, 70)))
    for i in range(int(3.1 * FPS)):                                         # 0-3.1s chat
        save(chat_frame(bg, i / FPS, name))
    sub = lambda c: c.replace("{NAME}", name).replace('"Harsh"', f'"{sender}"')
    tabs = ["BirthdayCard.jsx", "Cake.jsx", "card.config.js"]
    for code, fname in ((CODE_A, "BirthdayCard.jsx"), (CODE_C, "Cake.jsx"), (CODE_B, "card.config.js")):
        sheet, hgt = code_clip.render_sheet(sub(code))
        for j, im in enumerate(code_clip.scroll_frames(sheet, hgt, fname, tabs, int(0.8 * FPS))):  # 3 x 0.8s
            if j < 4:
                flash(im, 1 - j / 4)
            save(im)
    dur = 1.2
    for i in range(int(dur * FPS)):                                         # loader
        im = loader_frame(i / FPS, dur, name)
        save(im)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(fr / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in fr.glob("*.jpg"):
        p.unlink()
    fr.rmdir()
    print("intro seconds:", k / FPS)


if __name__ == "__main__":
    main()
