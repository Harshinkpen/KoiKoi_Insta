"""Render a Koi Koi brand reel (1080x1920 MP4) from a post folder's reel.json.

Usage: python scripts/make_reel.py posts/<post-id>
Writes posts/<post-id>/reel.mp4 and posts/<post-id>/cover.jpg.

reel.json:
{
  "background": "yellow" | "cream" | "pink" | "plum",
  "scenes": [
    {"headline": "Say sorry\\n*properly*",   # *word* = accent colour, \\n = line break
     "note": "he actually tried",            # optional Caveat line, a heart is drawn after it
     "sub": "small supporting line",         # optional Plus Jakarta Sans line
     "duration": 3.5},
    ...
  ],
  "cta": "Create yours"                      # shown on the final scene
}
Brand rules (from the Koi Koi guideline): Calistoga for headlines, Plus Jakarta Sans for
sub-lines/CTAs, Caveat for at most one handwritten note per creative. Logo top-left,
koikoiapp.com top-right, CTA pill bottom-left.
"""
import json, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H, FPS = 1080, 1920, 30
PAD = 96

PINK, PURPLE, VIOLET = "#E11D74", "#B83FC4", "#8B5CF6"
PLUM, CREAM, YELLOW, PEACH, LAVENDER = "#2B1420", "#FDF6F0", "#FFE7A8", "#FFC9A8", "#EDE4FF"

THEMES = {
    "yellow": {"stops": [CREAM, YELLOW], "ink": PLUM, "accent": PINK, "note": PINK,
               "cta_bg": PINK, "cta_fg": "#FFFFFF", "chrome": PLUM},
    "cream":  {"stops": [CREAM, "#FBEFE6"], "ink": PLUM, "accent": PURPLE, "note": PINK,
               "cta_bg": PEACH, "cta_fg": PLUM, "chrome": PLUM},
    "pink":   {"stops": ["#FFB8D2", "#E7A0D6", YELLOW], "ink": PLUM, "accent": "#FFFFFF",
               "note": PLUM, "cta_bg": PINK, "cta_fg": "#FFFFFF", "chrome": PLUM},
    "plum":   {"stops": ["#5B2AA0", "#4A1648", "#3A1030"], "ink": "#FFFFFF", "accent": "#FF4D9A",
               "note": YELLOW, "cta_bg": "#FFFFFF", "cta_fg": PINK, "chrome": "#FFFFFF"},
}


def font(name, size, weight=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        f.set_variation_by_axes([weight])
    return f


F_HEAD = lambda s: font("Calistoga-Regular.ttf", s)
F_SUB = lambda s, w=500: font("PlusJakartaSans.ttf", s, w)
F_NOTE = lambda s: font("Caveat.ttf", s, 700)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def gradient(stops):
    cols = [hex2rgb(c) for c in stops]
    img = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1) * (len(cols) - 1)
        i = min(int(t), len(cols) - 2)
        f = t - i
        img.putpixel((0, y), tuple(int(cols[i][k] + (cols[i + 1][k] - cols[i][k]) * f) for k in range(3)))
    return img.resize((W, H))


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def parse_runs(line):
    """'Say *sorry*' -> [('Say ', False), ('sorry', True)]"""
    runs, accent, buf = [], False, ""
    for ch in line:
        if ch == "*":
            if buf:
                runs.append((buf, accent))
            buf, accent = "", not accent
        else:
            buf += ch
    if buf:
        runs.append((buf, accent))
    return runs


def fit_headline(text, max_w):
    for size in range(150, 60, -4):
        f = F_HEAD(size)
        widths = [sum(f.getlength(t) for t, _ in parse_runs(l)) for l in text.split("\n")]
        if max(widths) <= max_w:
            return f, size
    return F_HEAD(60), 60


def draw_heart(d, x, y, s, color, width=6):
    # outline heart, s = width in px
    pts = []
    for i in range(0, 361, 6):
        a = math.radians(i)
        hx = 16 * math.sin(a) ** 3
        hy = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((x + hx * s / 34, y - hy * s / 34))
    d.line(pts, fill=color, width=width, joint="curve")


def layer(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def paste_fade(base, img, xy, alpha):
    if alpha <= 0:
        return
    if alpha < 1:
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img = img.copy()
        img.putalpha(a)
    base.alpha_composite(img, (int(xy[0]), int(xy[1])))


def render_headline(text, theme):
    f, size = fit_headline(text, W - 2 * PAD)
    lh = int(size * 1.12)
    lines = text.split("\n")
    img = layer((W - 2 * PAD, lh * len(lines) + 20))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        x = 0
        for t, acc in parse_runs(line):
            d.text((x, i * lh), t, font=f, fill=theme["accent"] if acc else theme["ink"])
            x += f.getlength(t)
    return img


def render_note(text, theme):
    f = F_NOTE(84)
    w = int(f.getlength(text)) + 90
    img = layer((w, 120))
    d = ImageDraw.Draw(img)
    d.text((0, 0), text, font=f, fill=theme["note"])
    draw_heart(d, w - 40, 62, 52, theme["note"], 5)
    return img


def render_sub(text, theme):
    f = F_SUB(46, 500)
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if f.getlength(trial) > W - 2 * PAD and cur:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    lines.append(cur)
    img = layer((W - 2 * PAD, 64 * len(lines) + 10))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        d.text((0, i * 64), l, font=f, fill=theme["ink"])
    return img


def render_cta(text, theme):
    f = F_SUB(46, 700)
    w = int(f.getlength(text)) + 110
    img = layer((w, 112))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, 111), radius=56, fill=theme["cta_bg"])
    d.text((55, 56), text, font=f, fill=theme["cta_fg"], anchor="lm")
    return img


def render_chrome(theme):
    img = layer((W, 220))
    d = ImageDraw.Draw(img)
    icon = Image.open(ROOT / "assets" / "logo_icon.png").convert("RGBA")
    icon = icon.resize((84, int(84 * icon.height / icon.width)), Image.LANCZOS)
    img.alpha_composite(icon, (PAD, 110 - icon.height // 2))
    d.text((PAD + 104, 110), "Koi Koi", font=F_HEAD(54), fill=theme["chrome"], anchor="lm")
    d.text((W - PAD, 110), "koikoiapp.com", font=F_SUB(36, 500), fill=theme["chrome"], anchor="rm")
    return img


def build(post_dir):
    spec = json.loads((post_dir / "reel.json").read_text())
    theme = THEMES[spec.get("background", "yellow")]
    bg = gradient(theme["stops"]).convert("RGBA")
    chrome = render_chrome(theme)
    scenes = spec["scenes"]
    cta = render_cta(spec.get("cta", "Create yours"), theme)

    prepared = []
    for i, sc in enumerate(scenes):
        items = [render_headline(sc["headline"], theme)]
        if sc.get("note"):
            items.append(render_note(sc["note"], theme))
        if sc.get("sub"):
            items.append(render_sub(sc["sub"], theme))
        gap = 44
        total = sum(it.height for it in items) + gap * (len(items) - 1)
        y = int(H * 0.44 - total / 2)
        placed = []
        for it in items:
            placed.append((it, y))
            y += it.height + gap
        prepared.append((sc.get("duration", 3.0), placed, i == len(scenes) - 1))

    out = post_dir / "reel.mp4"
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-profile:v", "high", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "128k", str(out)],
        stdin=subprocess.PIPE)

    cover = None
    for dur, placed, last in prepared:
        n = int(dur * FPS)
        for k in range(n):
            t = k / FPS
            frame = bg.copy()
            frame.alpha_composite(chrome, (0, 0))
            out_fade = 1 - ease((t - (dur - 0.3)) / 0.3) if not last else 1.0
            for j, (img, y) in enumerate(placed):
                p = ease((t - 0.15 - j * 0.35) / 0.6)
                paste_fade(frame, img, (PAD, y + (1 - p) * 60), p * out_fade)
            if last:
                p = ease((t - 0.4 - len(placed) * 0.35) / 0.6)
                paste_fade(frame, cta, (PAD, H - 300 + (1 - p) * 40), p)
            rgb = frame.convert("RGB")
            if last and k == n - 1:
                cover = rgb
            ff.stdin.write(rgb.tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("ffmpeg failed")
    # Cover: first scene fully shown (hook frame) reads best in the grid.
    first_dur, first_placed, _ = prepared[0]
    frame = bg.copy()
    frame.alpha_composite(chrome, (0, 0))
    for img, y in first_placed:
        frame.alpha_composite(img, (PAD, y))
    frame.convert("RGB").save(post_dir / "cover.jpg", quality=92)
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(Path(sys.argv[1]).resolve())
