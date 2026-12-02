"""@koikoi_builds "POV" intro: blurred code + POV line -> flash -> zoomed code scrolling fast with a second line.

Usage: python scripts/builds_pov_intro.py <out_dir> <name> [lines.json]
lines.json: {"pov": [["line 1", ""], ["line 2", "1f494"]], "build": [["So you make her", ""], ["something special…", "1f4bb"]]}
Writes <out_dir>/intro.mp4 (silent, 1080x1920, 30 fps).
"""
import json, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, ease, FPS, W, H  # noqa: E402
from builds_intro_v2 import CODE_A, CODE_B, tokens  # noqa: E402

CODE_C = r'''// Cake.jsx
import { useState } from "react";
import { motion } from "framer-motion";
import { blowSound, sparkle } from "./effects";

export function Cake({ candles = 1, onWish }) {
  const [lit, setLit] = useState(true);
  const [smoke, setSmoke] = useState(false);

  const blow = () => {
    blowSound.play();
    setLit(false);
    setSmoke(true);
    sparkle({ count: 60, spread: 120 });
    setTimeout(onWish, 1400);
  };

  return (
    <motion.div className="cake-wrap"
      initial={{ scale: 0.6, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{ type: "spring", bounce: 0.4 }}>
      <h2 className="title">Cake first. Obviously 🎂</h2>
      <div className="cake">
        <div className="layer bottom" />
        <div className="layer middle" />
        <div className="layer top" />
        {Array.from({ length: candles }).map((_, i) => (
          <Candle key={i} lit={lit} smoke={smoke} />
        ))}
      </div>
      <button className="btn-pink" onClick={blow}>
        Make a wish & blow ✨
      </button>
    </motion.div>
  );
}

// Letter.jsx
export function Letter({ to, from, text, typeSpeed = 28, onDone }) {
  const [shown, setShown] = useState("");
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    let i = 0;
    const t = setInterval(() => {
      setShown(text.slice(0, ++i));
      if (i >= text.length) { clearInterval(t); setTimeout(onDone, 2500); }
    }, typeSpeed);
    return () => clearInterval(t);
  }, [open]);

  return (
    <div className="letter-scene">
      {!open ? (
        <Envelope seal="heart" onOpen={() => setOpen(true)}>
          Before this ends, {to}…
        </Envelope>
      ) : (
        <Paper>
          <p className="greeting">Dear {to},</p>
          <p className="body">{shown}<Caret /></p>
          <p className="sign">— with love, {from}</p>
        </Paper>
      )}
    </div>
  );
}

// PhotoStack.jsx
export function PhotoStack({ photos, captions, onDone }) {
  const [top, setTop] = useState(0);
  const next = () => (top + 1 < photos.length ? setTop(top + 1) : onDone());
  return (
    <div className="stack" onClick={next}>
      {photos.map((src, i) => (
        <Polaroid key={src} src={src}
                  caption={captions[i]}
                  rotate={(i % 2 ? 1 : -1) * (4 + i * 2)}
                  hidden={i < top} />
      ))}
      <p className="hint">Remember these? 📸 tap to see more</p>
    </div>
  );
}
'''


MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
LINES = {"pov": [["POV: It's her birthday…", ""], ["but you can't be there", "1f494"]],
         "build": [["So you make her", ""], ["something special…", "1f4bb"]]}


FROM = "Gaurav"


def code_sheet(code, name, size=34, lh=50):
    f = ImageFont.truetype(MONO, size)
    lines = code.replace("{NAME}", name).replace('"Harsh"', f'"{FROM}"').rstrip("\n").split("\n")
    sheet = Image.new("RGBA", (W, 320 + lh * len(lines) + H), (13, 13, 20, 255))
    d = ImageDraw.Draw(sheet)
    d.rectangle((0, 0, 108, sheet.size[1]), fill=(17, 17, 25))
    cw = d.textlength("m", font=f)
    for n, line in enumerate(lines):
        y = 320 + n * lh
        ind = len(line) - len(line.lstrip(" "))
        for g in range(0, ind, 2):                     # indent guides
            gx = 130 + g * cw
            d.line([(gx, y - 6), (gx, y + lh - 6)], fill=(40, 40, 52), width=2)
        d.text((96, y), f"{n + 1:>3}", font=f, fill=(95, 95, 110), anchor="ra")
        x = 130
        for txt, col in tokens(line):
            clean = re.sub(r"[\U0001F300-\U0001FAFF☀-➿❤️]", "", txt)
            d.text((x, y), clean, font=f, fill=col)
            x += d.textlength(clean, font=f)
    return sheet, lh * len(lines)


def minimap(img, sheet_h, s, view_h):
    d = ImageDraw.Draw(img)
    x0 = W - 70
    d.rectangle((x0, 70, W, H), fill=(17, 17, 25))
    for yy in range(80, H, 9):                          # fake minimap lines
        ln = ((yy * 7919) % 41) + 8
        d.line([(x0 + 8, yy), (x0 + 8 + ln, yy)], fill=(70, 70, 95), width=3)
    top = 70 + int((H - 70) * s / max(1, sheet_h))
    hh = max(60, int((H - 70) * view_h / max(1, sheet_h)))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rectangle((x0, top, W, top + hh), fill=(255, 255, 255, 40))
    img.alpha_composite(ov)


def tab_bar(img, fname):
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 70), fill=(24, 24, 32))
    d.rectangle((0, 0, 330, 70), fill=(13, 13, 20))
    d.line([(0, 68), (330, 68)], fill=(255, 79, 139), width=4)
    d.text((26, 35), fname, font=font(28, 600), fill=(230, 230, 235), anchor="lm")
    d.text((360, 35), "Cake.jsx    Letter.jsx    card.config.js", font=font(28, 500), fill=(120, 120, 135), anchor="lm")


def text_card(img, lines, k, y0, dark=True):
    """Bold white lines with emoji. dark=True draws a dark rounded box behind (like his top banner)."""
    f = font(70, 800)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    widths = [d.textlength(t, font=f) + (86 if cp else 0) for t, cp in lines]
    h = 40 + 92 * len(lines)
    if dark:
        bw = max(widths) + 90
        d.rounded_rectangle(((W - bw) / 2, y0, (W + bw) / 2, y0 + h), 40, fill=(8, 8, 12, int(225 * k)))
    a = int(255 * k)
    for i, (t, cp) in enumerate(lines):
        x = (W - widths[i]) / 2
        y = y0 + 20 + i * 92
        if not dark:  # soft shadow for text straight on the blurred background
            d.text((x + 3, y + 4), t, font=f, fill=(0, 0, 0, int(160 * k)))
        d.text((x, y), t, font=f, fill=(255, 255, 255, a))
        if cp:
            e = emoji(cp, 70)
            if e:
                e.putalpha(e.getchannel("A").point(lambda v: int(v * k)))
                layer.alpha_composite(e, (int(x + d.textlength(t, font=f) + 14), int(y + 6)))
    img.alpha_composite(layer)


def flash(img, k):
    img.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * k))))


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    name = sys.argv[2] if len(sys.argv) > 2 else "Priya"
    cfg = dict(LINES)
    if len(sys.argv) > 3:
        cfg.update(json.loads(Path(sys.argv[3]).read_text()))
    fr = out / "frames"; fr.mkdir(exist_ok=True)
    k = 0

    def save(im):
        nonlocal k
        im.convert("RGB").save(fr / f"{k:05d}.jpg", quality=92); k += 1

    global FROM
    FROM = cfg.get("from", FROM)
    import code_clip
    sub = lambda c: c.replace("{NAME}", name).replace('"Harsh"', f'"{FROM}"')
    sa, ha = code_clip.render_sheet(sub(CODE_A))
    sb, hb = code_clip.render_sheet(sub(CODE_B))
    # 0-3.2s: blurred, dark code slowly drifting + POV line
    base = sa.crop((0, 0, W, H + 200)).convert("RGBA").filter(ImageFilter.GaussianBlur(9))
    dim = Image.new("RGBA", base.size, (0, 0, 0, 150))
    base = Image.alpha_composite(base, dim)
    for i in range(int(3.2 * FPS)):
        t = i / FPS
        img = base.crop((0, int(t * 40), W, int(t * 40) + H)).copy()
        text_card(img, cfg["pov"], ease(t / 0.5), 820, dark=False)
        if t > 3.05:
            flash(img, (t - 3.05) / 0.15)
        save(img)

    # 3.2-8.0s: sharp, zoomed code scrolling fast (two files, flash between) + "build" line on top
    sc, hc = code_clip.render_sheet(sub(CODE_C))
    tabs = ["BirthdayCard.jsx", "Cake.jsx", "card.config.js"]
    t = 3.2
    cut = float(cfg.get("cut_seconds", 0.8))          # each of the 3 code cuts (Harsh: keep the code part short)
    end = t + 3 * cut
    for sheet, hgt, fname, secs in ((sa, ha, "BirthdayCard.jsx", cut), (sc, hc, "Cake.jsx", cut), (sb, hb, "card.config.js", cut)):
        frames = code_clip.scroll_frames(sheet, hgt, fname, tabs, int(secs * FPS))
        for i, img in enumerate(frames):
            tt = t + i / FPS
            kk = ease((tt - 3.3) / 0.25) if tt < end - 0.25 else max(0, 1 - (tt - (end - 0.25)) / 0.25)
            text_card(img, cfg["build"], kk, 190)
            if i < 4:
                flash(img, 1 - i / 4)
            save(img)
        t += secs

    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(fr / "%05d.jpg"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out / "intro.mp4")], check=True)
    for p in fr.glob("*.jpg"):
        p.unlink()
    fr.rmdir()
    print("intro seconds:", k / FPS)


if __name__ == "__main__":
    main()
