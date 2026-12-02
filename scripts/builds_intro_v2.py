"""@koikoi_builds intro v2: Instagram-style DM hook -> fast-scrolling code editor -> loader (1080x1920, 30 fps).

Usage: python scripts/builds_intro_v2.py <out_dir> <name>
Writes <out_dir>/intro.mp4 (silent).
"""
import json, math, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, loader_frame, ease, FPS, W, H  # noqa: E402

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
# Chat lines (text, emoji codepoint). Override with a JSON file: {"msg1": [..], "msg2": [..], "reply": [..], "pov": ".."}
MSG = {"msg1": ["It's my birthday today", "1f382"], "msg2": ["Where's my gift??", "1f440"],
       "reply": ["Wait na… your surprise is loading", "1f48c"], "pov": ""}
IG_BG, IG_GREY, IG_TXT2 = (0, 0, 0), (38, 38, 38), (168, 168, 168)
OUT_A, OUT_B = (128, 40, 245), (55, 110, 250)   # outgoing bubble gradient (purple -> blue)


# ---------------------------------------------------------------- Instagram-style DM
def grad_bubble(w, h, r):
    g = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(g)
    for x in range(w):
        t = x / max(1, w - 1)
        gd.line([(x, 0), (x, h)], fill=tuple(int(OUT_A[i] + (OUT_B[i] - OUT_A[i]) * t) for i in range(3)) + (255,))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    g.putalpha(m)
    return g


def avatar(size, letter="P"):
    a = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(a)
    for i in range(size):  # pink-orange gradient
        t = i / size
        d.line([(0, i), (size, i)], fill=(int(255 - 30 * t), int(110 + 60 * t), int(170 - 90 * t), 255))
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255)
    a.putalpha(m)
    ImageDraw.Draw(a).text((size / 2, size / 2), letter, font=font(int(size * 0.46), 800), fill="white", anchor="mm")
    return a


def draw_icons(d):
    # back chevron
    d.line([(62, 208), (40, 230), (62, 252)], fill="white", width=6, joint="curve")
    # phone
    d.rounded_rectangle((842, 208, 872, 254), 8, outline="white", width=5)
    # video camera
    d.rounded_rectangle((930, 212, 984, 250), 10, outline="white", width=5)
    d.polygon([(986, 231), (1006, 216), (1006, 246)], outline="white", fill=None)
    d.line([(986, 231), (1006, 216), (1006, 246), (986, 231)], fill="white", width=5)


def status_bar(d):
    d.text((70, 60), "8:00", font=font(40, 700), fill="white", anchor="lm")
    for i, h in enumerate([12, 18, 24, 30]):  # signal
        d.rounded_rectangle((842 + i * 14, 74 - h, 852 + i * 14, 76), 3, fill="white")
    d.rounded_rectangle((920, 46, 990, 76), 9, outline="white", width=3)
    d.rounded_rectangle((926, 52, 974, 70), 5, fill="white")
    d.rectangle((993, 56, 998, 66), fill="white")


def text_w(d, text, f):
    return d.textlength(text, font=f)


def bubble_in(img, y, text, cp, k, show_avatar):
    d = ImageDraw.Draw(img)
    f = font(46, 500)
    tw = text_w(d, text, f) + (64 if cp else 0)
    x0 = 150
    box = (x0, y, x0 + int(tw) + 76, y + 112)
    a = int(255 * k)
    d.rounded_rectangle(box, 56, fill=IG_GREY + (a,))
    if k > 0.4:
        d.text((x0 + 38, y + 56), text, font=f, fill=(255, 255, 255, a), anchor="lm")
        if cp:
            e = emoji(cp, 54)
            if e:
                img.alpha_composite(e, (int(x0 + 38 + text_w(d, text, f) + 10), y + 29))
    if show_avatar:
        img.alpha_composite(avatar(76), (52, y + 36))
    return box[3]


def bubble_out(img, y, text, cp, k):
    d = ImageDraw.Draw(img)
    f = font(46, 500)
    tw = int(text_w(d, text, f) + (64 if cp else 0) + 76)
    x1 = W - 44
    g = grad_bubble(tw, 112, 56)
    g.putalpha(g.getchannel("A").point(lambda v: int(v * k)))
    img.alpha_composite(g, (x1 - tw, y))
    if k > 0.4:
        d.text((x1 - tw + 38, y + 56), text, font=f, fill="white", anchor="lm")
        if cp:
            e = emoji(cp, 54)
            if e:
                img.alpha_composite(e, (int(x1 - tw + 38 + text_w(d, text, f) + 10), y + 29))
    return y + 112


def typing_dots(img, y, t):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((150, y, 330, y + 100), 50, fill=IG_GREY)
    for i in range(3):
        ph = (t * 3 - i * 0.25) % 1
        r = 11 + 4 * max(0, math.sin(ph * math.pi))
        c = 140 + int(100 * max(0, math.sin(ph * math.pi)))
        cx = 200 + i * 40
        d.ellipse((cx - r, y + 50 - r, cx + r, y + 50 + r), fill=(c, c, c))
    img.alpha_composite(avatar(76), (52, y + 24))


def dm_frame(t, name, typed=""):
    img = Image.new("RGBA", (W, H), IG_BG + (255,))
    d = ImageDraw.Draw(img)
    status_bar(d)
    draw_icons(d)
    img.alpha_composite(avatar(96), (92, 182))
    d.text((210, 208), name.lower() + " 🌸".replace(" 🌸", ""), font=font(42, 700), fill="white")
    e = emoji("1f338", 40)
    if e:
        img.alpha_composite(e, (int(214 + text_w(d, name.lower(), font(42, 700))), 210))
    d.text((210, 256), "Active now", font=font(32, 500), fill=IG_TXT2)
    d.line([(0, 320), (W, 320)], fill=(28, 28, 28), width=2)
    # profile intro block (like the top of a DM thread)
    img.alpha_composite(avatar(190), (W // 2 - 95, 400))
    d.text((W // 2, 640), name, font=font(46, 800), fill="white", anchor="mm")
    d.text((W // 2, 694), f"{name.lower()}_{''.join(c for c in 'xo')} · Instagram", font=font(32, 500), fill=IG_TXT2, anchor="mm")
    d.rounded_rectangle((W // 2 - 150, 740, W // 2 + 150, 810), 18, fill=IG_GREY)
    d.text((W // 2, 775), "View profile", font=font(34, 700), fill="white", anchor="mm")
    d.text((W // 2, 900), "TODAY 7:58 PM", font=font(30, 600), fill=IG_TXT2, anchor="mm")

    y = 960
    k1 = ease((t - 0.55) / 0.18)
    if 0.12 < t < 0.55:
        typing_dots(img, y, t)
    elif k1 > 0:
        y = bubble_in(img, y, MSG["msg1"][0], MSG["msg1"][1], k1, show_avatar=False) + 14
        k2 = ease((t - 1.25) / 0.18)
        if 0.7 < t < 1.25:
            typing_dots(img, y, t)
        elif k2 > 0:
            y = bubble_in(img, y, MSG["msg2"][0], MSG["msg2"][1], k2, show_avatar=True) + 40
    ko = ease((t - 2.55) / 0.15)
    if ko > 0:
        bubble_out(img, y, MSG["reply"][0], MSG["reply"][1], ko)
        d.text((W - 60, y + 140), "Seen", font=font(30, 500), fill=IG_TXT2, anchor="rm") if t > 2.9 else None

    # message bar
    bar = (34, 1770, W - 34, 1876)
    d.rounded_rectangle(bar, 53, fill=(20, 20, 20), outline=(54, 54, 54), width=2)
    d.ellipse((50, 1784, 128, 1862), fill=(55, 110, 250))
    d.rounded_rectangle((72, 1806, 106, 1838), 6, outline="white", width=4)
    d.ellipse((81, 1814, 97, 1830), outline="white", width=3)
    if typed and ko <= 0:
        d.text((150, 1823), typed, font=font(42, 500), fill="white", anchor="lm")
        cx = 150 + text_w(d, typed, font(42, 500)) + 4
        if int(t * 4) % 2 == 0:
            d.rectangle((cx, 1798, cx + 4, 1848), fill=(55, 110, 250))
        d.text((W - 80, 1823), "Send", font=font(40, 700), fill=(80, 140, 255), anchor="rm")
    else:
        d.text((150, 1823), "Message...", font=font(42, 500), fill=IG_TXT2, anchor="lm")
        for i, x in enumerate([820, 900, 980]):  # mic / gallery / sticker
            d.ellipse((x - 20, 1803, x + 20, 1843), outline="white", width=4)
    if MSG.get("pov"):
        pov_banner(img, MSG["pov"], t)
    return img


def pov_banner(img, text, t):
    """Big hook text on a white rounded card near the top, like the reference reels' POV line."""
    f = font(54, 800)
    d = ImageDraw.Draw(img)
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if d.textlength(test, font=f) > W - 200:
            lines.append(cur); cur = w_
        else:
            cur = test
    lines.append(cur)
    k = ease(t / 0.25)
    h = 40 + 72 * len(lines)
    y0 = 1430
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((60, y0, W - 60, y0 + h), 36, fill=(255, 255, 255, int(245 * k)))
    for i, ln in enumerate(lines):
        ld.text((W // 2, y0 + 20 + 36 + i * 72), ln, font=f, fill=(20, 10, 16, int(255 * k)), anchor="mm")
    img.alpha_composite(layer)


# ---------------------------------------------------------------- fast-scrolling code editor
CODE_A = r'''import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import confetti from "canvas-confetti";
import { GiftBox, Cake, Balloon, PhotoStack, Letter } from "./scenes";
import { playSong, fadeOut } from "./audio";
import { CARD } from "./card.config";

// one tiny website, made only for {NAME}
export default function BirthdayCard() {
  const [scene, setScene] = useState("unwrap");
  const [popped, setPopped] = useState([]);
  const [wished, setWished] = useState(false);

  useEffect(() => {
    document.title = `Happy Birthday, ${CARD.name}!`;
    playSong(CARD.song, { loop: true, volume: 0.8 });
    return () => fadeOut();
  }, []);

  const next = (to) => {
    confetti({ particleCount: 120, spread: 80,
               colors: ["#ff4f8b", "#ffd166", "#fff4ec"] });
    setTimeout(() => setScene(to), 450);
  };

  return (
    <main className="min-h-screen bg-plum text-cream">
      <AnimatePresence mode="wait">
        {scene === "unwrap" && (
          <GiftBox key="gift" to={CARD.name}
                   from={CARD.from}
                   onOpen={() => next("hello")} />
        )}
        {scene === "hello" && (
          <motion.h1 key="hello"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            className="font-serif text-6xl text-koi-pink">
            Happy Birthday, {CARD.name} 🎂
          </motion.h1>
        )}
        {scene === "cake" && (
          <Cake key="cake" candles={1}
                onWish={() => { setWished(true); next("balloons"); }} />
        )}
        {scene === "balloons" && (
          <Balloon.Group key="balloons"
            reasons={CARD.reasons}
            popped={popped}
            onPop={(i) => setPopped([...popped, i])}
            onDone={() => next("photos")} />
        )}
        {scene === "photos" && (
          <PhotoStack key="photos" photos={CARD.photos}
                      captions={CARD.captions}
                      onDone={() => next("letter")} />
        )}
        {scene === "letter" && (
          <Letter key="letter" to={CARD.name}
                  text={CARD.letter} typeSpeed={28}
                  onDone={() => next("finale")} />
        )}
      </AnimatePresence>
    </main>
  );
}
'''

CODE_B = r'''// card.config.js
export const CARD = {
  name: "{NAME}",
  from: "Harsh",
  song: "/audio/our-song.mp3",
  reasons: [
    "Your laugh is my favourite sound in the whole world",
    "You make even boring Mondays feel like a date",
    "You remember the tiny things I forget I ever said",
    "You're my safe place, my best friend and my favourite person",
  ],
  photos: [
    "/photos/first-trip.jpg",
    "/photos/that-evening.jpg",
    "/photos/your-smile.jpg",
  ],
  captions: ["Our first trip together 💛", "That evening with you 🌸", "This smile 🫶"],
  letter: `Happy Birthday, {NAME}! 🎂
I don't say it enough, but you make every single day
better just by being in it. Thank you for the laughs,
the patience and all the tiny things you do for me.
Here's to your best year yet. I'm so lucky it's with you ❤️`,
  theme: {
    bg: "#220a1a",
    accent: "#ff4f8b",
    paper: "#fff4ec",
    font: "Playfair Display",
  },
};

// Balloon.jsx
export function Group({ reasons, popped, onPop, onDone }) {
  useEffect(() => {
    if (popped.length === reasons.length) setTimeout(onDone, 900);
  }, [popped]);
  return (
    <div className="flex gap-6 justify-center mt-24">
      {reasons.map((r, i) => (
        <Balloon key={i} color={COLORS[i % 4]}
                 popped={popped.includes(i)}
                 onClick={() => onPop(i)}>
          <Reason n={i + 1}>{r}</Reason>
        </Balloon>
      ))}
    </div>
  );
}
'''

KW = re.compile(r"\b(import|from|export|default|function|const|let|return|if|true|false|new|useState|useEffect|setTimeout)\b")
STR = re.compile(r"(\"[^\"]*\"|`[^`]*`?|'[^']*')")
TAG = re.compile(r"(</?[A-Za-z.]+|/?>)")
COLORS = {"kw": (197, 134, 192), "str": (206, 145, 120), "tag": (78, 201, 176), "com": (106, 153, 85),
          "txt": (212, 212, 212), "num": (181, 206, 168), "attr": (156, 220, 254)}


def tokens(line):
    if line.strip().startswith("//"):
        return [(line, COLORS["com"])]
    spans = []
    for rx, c in ((STR, "str"), (KW, "kw"), (TAG, "tag")):
        for m in rx.finditer(line):
            if not any(a <= m.start() < b for a, b, _ in spans):
                spans.append((m.start(), m.end(), COLORS[c]))
    spans.sort()
    out, pos = [], 0
    for a, b, c in spans:
        if a > pos:
            seg = line[pos:a]
            for part in re.split(r"(\b\w+(?==))", seg):
                if part:
                    out.append((part, COLORS["attr"] if re.fullmatch(r"\w+", part) and part + "=" in seg else COLORS["txt"]))
        out.append((line[a:b], c))
        pos = b
    if pos < len(line):
        out.append((line[pos:], COLORS["txt"]))
    return out


def render_code_sheet(code, name, fname):
    f = ImageFont.truetype(MONO, 30)
    lines = code.replace("{NAME}", name).rstrip("\n").split("\n")
    LH = 46
    sheet = Image.new("RGBA", (W, 260 + LH * len(lines) + H), (30, 30, 30, 255))
    d = ImageDraw.Draw(sheet)
    for n, line in enumerate(lines):
        y = 260 + n * LH
        d.text((92, y), f"{n + 1:>3}", font=f, fill=(110, 110, 110), anchor="ra")
        x = 120
        for txt, col in tokens(line):
            clean = re.sub(r"[\U0001F300-\U0001FAFF☀-➿❤️]", "", txt)
            d.text((x, y), clean, font=f, fill=col)
            x += d.textlength(clean, font=f)
    return sheet, len(lines) * LH


def editor_chrome(img, fname, other):
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 64), fill=(50, 50, 52))           # title bar
    for i, c in enumerate([(255, 95, 87), (255, 189, 46), (40, 200, 64)]):
        d.ellipse((24 + i * 38, 20, 48 + i * 38, 44), fill=c)
    d.text((W // 2, 32), "koikoi-birthday — Visual Studio Code", font=font(26, 600), fill=(200, 200, 200), anchor="mm")
    d.rectangle((0, 64, W, 128), fill=(37, 37, 38))         # tabs
    d.rectangle((0, 64, 360, 128), fill=(30, 30, 30))
    d.line([(0, 64), (360, 64)], fill=(255, 79, 139), width=4)
    d.text((30, 96), fname, font=font(28, 600), fill="white", anchor="lm")
    d.text((390, 96), other, font=font(28, 500), fill=(150, 150, 150), anchor="lm")
    d.rectangle((0, 128, W, 176), fill=(30, 30, 30))        # breadcrumb
    d.text((30, 152), f"src  ›  components  ›  {fname}", font=font(24, 500), fill=(160, 160, 160), anchor="lm")
    d.rectangle((W - 18, 180, W, H), fill=(40, 40, 40))     # scrollbar track


def code_scroll_frames(sheet, code_h, fname, other, n_frames, start=0.0, end=1.0):
    max_scroll = max(0, code_h - (H - 300))
    frames = []
    for i in range(n_frames):
        t = start + (end - start) * (i / max(1, n_frames - 1))
        s = int(max_scroll * (t * t * (3 - 2 * t)))        # smooth fast scroll
        img = sheet.crop((0, s, W, s + H)).copy()
        editor_chrome(img, fname, other)
        d = ImageDraw.Draw(img)
        th = int((H - 180) * (H - 300) / max(H - 300, code_h))
        ty = 180 + int((H - 180 - th) * (s / max(1, max_scroll)))
        d.rectangle((W - 16, ty, W - 2, ty + th), fill=(110, 110, 110))
        cy = 260 + int(((t * 0.85) * code_h)) - s
        d.rectangle((300, cy, 304, cy + 38), fill=(255, 255, 255))  # cursor
        frames.append(img)
    return frames


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Priya"
    frames_dir = out / "frames"; frames_dir.mkdir(exist_ok=True)
    k = 0

    def save(im):
        nonlocal k
        im.convert("RGB").save(frames_dir / f"{k:05d}.jpg", quality=92); k += 1

    if len(sys.argv) > 3:
        MSG.update(json.loads(Path(sys.argv[3]).read_text()))
    reply = MSG["reply"][0]
    for i in range(int(3.3 * FPS)):                       # 0-3.3s DM hook
        t = i / FPS
        typed = reply[:int(len(reply) * ease((t - 1.6) / 0.85))] if t > 1.6 else ""
        save(dm_frame(t, name, typed))
    sa, ha = render_code_sheet(CODE_A, name, "BirthdayCard.jsx")
    for im in code_scroll_frames(sa, ha, "BirthdayCard.jsx", "card.config.js", int(1.0 * FPS)):
        save(im)                                          # 3.3-4.3s fast scroll file 1
    sb, hb = render_code_sheet(CODE_B, name, "card.config.js")
    for im in code_scroll_frames(sb, hb, "card.config.js", "BirthdayCard.jsx", int(0.9 * FPS)):
        save(im)                                          # 4.3-5.2s fast scroll file 2
    for i in range(int(1.5 * FPS)):                       # 5.2-6.7s loader
        save(loader_frame(i / FPS, name))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames_dir / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in frames_dir.glob("*.jpg"):
        p.unlink()
    frames_dir.rmdir()
    print("intro seconds:", k / FPS)


if __name__ == "__main__":
    main()
