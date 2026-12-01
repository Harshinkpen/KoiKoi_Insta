"""Koi Koi "laptop preview" reel: card footage on a laptop + hook text on top + yellow CTA box.

Usage: python scripts/make_laptop_reel.py posts/<post-id>
Reads posts/<post-id>/reel.json, writes reel.mp4 and cover.jpg in that folder.

reel.json:
{
  "format": "laptop",
  "footage": "assets/footage/birthday-laptop-K584.mp4",  # laptop footage of the card playing
  "footage_has_text": true,     # true if the footage already has a hook/CTA burned in (covers them)
  "hook": "Best Birthday Gift of the Year! 😭🧡",            # white bold line on the black top band
  "cta": "Comment \\"Birthday\\" For link",                   # black text on the yellow box
  "trim": [0, 27.1],            # optional seconds range of the footage to use
  "cover_at": 6.5,              # optional second used for the cover image
  "audio": "assets/audio/x.m4a",# optional soundtrack baked into the video (audio the brand may use)
  "keep_cta": false,            # true: keep the footage's own CTA box, only replace the hook
  "cta_color": "#8730F5",       # optional CTA box colour (default yellow); "cta_text_color": "white"
}
Layout matches the reference reel (1080x1920): hook centred around y=296, CTA box 131-948 x 1378-1480.
The output has a silent audio track; music is attached at publish time through Instagram's
Audio API (post.json "audio_id").
"""
import json, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "assets" / "fonts"
W, H = 1080, 1920
YELLOW = (246, 249, 133, 255)
HOOK_Y = 296           # vertical centre of the hook line
HOOK_BAND = (0, 230, W, 385)        # area painted black when footage already has a hook
CTA_BOX = (131, 1378, 948, 1480)    # original CTA box; new box is never smaller than this

EMOJI_RE = re.compile(
    "([\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF❤❣⭐✨]"
    "[️‍\U0001F3FB-\U0001F3FF\U0001F300-\U0001FAFF♀♂❤]*)")


def font(name, size, weight=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if weight:
        try:
            f.set_variation_by_axes([weight] if "Inter" not in name else [32, weight])
        except Exception:
            f.set_variation_by_axes([weight])
    return f


def emoji_img(ch, size):
    """Twemoji PNGs (CC-BY 4.0), fetched from GitHub once and cached in assets/emoji/."""
    cps = "-".join(f"{ord(c):x}" for c in ch if ord(c) != 0xFE0F)
    path = ROOT / "assets" / "emoji" / f"{cps}.png"
    if not path.exists():
        import urllib.request
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://raw.githubusercontent.com/jdecked/twemoji/main/assets/72x72/{cps}.png"
        try:
            urllib.request.urlretrieve(url, path)
        except Exception:
            if len(ch) > 1:  # sequence not found: fall back to its first emoji
                return emoji_img(ch[0], size)
            return None
    im = Image.open(path).convert("RGBA")
    return im.resize((int(im.width * size / im.height), size), Image.LANCZOS)


def text_with_emoji(text, f, fill, emoji_size):
    parts = [p for p in EMOJI_RE.split(text) if p]
    pieces = []
    for p in parts:
        if EMOJI_RE.fullmatch(p):
            for e in re.findall(r"(?:.[\U0001F3FB-\U0001F3FF\uFE0F]*)(?:\u200D.[\U0001F3FB-\U0001F3FF\uFE0F]*)*", p):
                im = emoji_img(e, emoji_size)
                if im:
                    pieces.append(("img", im))
        else:
            pieces.append(("txt", p))
    asc, desc = f.getmetrics()
    h = max(asc + desc, emoji_size)
    width = sum(int(f.getlength(p)) if k == "txt" else p.width + 6 for k, p in pieces)
    out = Image.new("RGBA", (width + 10, h + 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    x = 0
    base = (h - (asc + desc)) // 2
    for k, p in pieces:
        if k == "txt":
            d.text((x, base), p, font=f, fill=fill)
            x += int(f.getlength(p))
        else:
            out.alpha_composite(p, (x + 3, (h - p.height) // 2 + 2))
            x += p.width + 6
    return out.crop(out.getbbox())


def fit(make, max_w, start):
    size = start
    while size > 20:
        im = make(size)
        if im.width <= max_w:
            return im
        size -= 2
    return make(size)


HOOK_FONT = FONTS / "HookFont.ttf"   # drop the brand's caption font here to use it


def hook_font(size):
    if HOOK_FONT.exists():
        return ImageFont.truetype(str(HOOK_FONT), size), 1.0
    return font("PlayfairDisplay.ttf", size, 700), 0.84   # condensed serif stand-in


def big_hook(text):
    """Large white 1-2 line hook centred above the laptop (reference style: 'Imagine wishing him at 12AM...')."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    words = text.split()
    for size in range(104, 50, -4):
        f, squeeze = hook_font(size)
        # greedy wrap into at most 2 lines measured with emoji as ~1em
        lines, cur = [], ""
        meas = lambda t: (f.getlength(EMOJI_RE.sub("", t)) * squeeze + size * 1.05 * len(EMOJI_RE.findall(t)))
        for w in words:
            trial = (cur + " " + w).strip()
            if meas(trial) > W - 150 and cur:
                lines.append(cur); cur = w
            else:
                cur = trial
        lines.append(cur)
        if len(lines) <= 2 and all(meas(l) <= W - 150 for l in lines):
            break
    imgs = []
    for l in lines:
        im = text_with_emoji(l, f, "white", int(size * 0.95))
        if squeeze != 1.0:
            im = im.resize((int(im.width * squeeze), im.height), Image.LANCZOS)
        imgs.append(im)
    gap = int(size * 0.12)
    total = sum(i.height for i in imgs) + gap * (len(imgs) - 1)
    y = 300 - total // 2
    for im in imgs:
        # soft shadow for readability
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.putalpha(im.getchannel("A").point(lambda a: a * 0.5))
        lay.alpha_composite(sh, ((W - im.width) // 2 + 3, y + 4))
        lay.alpha_composite(im, ((W - im.width) // 2, y)); y += im.height + gap
    return lay


def build_overlay(spec):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    if spec.get("footage_has_text", False):
        d.rectangle(HOOK_BAND, fill=(0, 0, 0, 255))
    if spec.get("hook"):
        if spec.get("hook_style", "big") == "big":
            ov.alpha_composite(big_hook(spec["hook"]), (0, 0))
        else:  # small one-line white sans (first reels)
            hook = fit(lambda s: text_with_emoji(spec["hook"], font("Inter.ttf", s, 700), "white", int(s * 1.05)),
                       W - 140, 58)
            ov.alpha_composite(hook, ((W - hook.width) // 2, HOOK_Y - hook.height // 2))
    # CTA: condensed bold serif, black on yellow.
    def cta_img(s):
        f = font("PlayfairDisplay.ttf", s, 900)
        t = spec["cta"]
        w = int(f.getlength(t)) + 20
        im = Image.new("RGBA", (w, s + 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 6), t, font=f, fill=spec.get("cta_text_color", "black"))
        im = im.crop(im.getbbox())
        return im.resize((int(im.width * 0.8), im.height), Image.LANCZOS)  # condense like the reference
    if spec.get("keep_cta"):
        return ov  # footage's own CTA box stays; only the hook changes
    cta = fit(cta_img, W - 160, 76)
    x0, y0, x1, y1 = CTA_BOX
    bw = max(x1 - x0, cta.width + 44)
    bx = (W - bw) // 2 if not spec.get("footage_has_text") else min(x0, (W - bw) // 2)
    bw = max(bw, x1 - bx) if spec.get("footage_has_text") else bw
    box = tuple(int(spec["cta_color"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) + (255,) \
        if spec.get("cta_color") else YELLOW
    d.rounded_rectangle((bx, y0, bx + bw, y1), radius=10, fill=box)
    ov.alpha_composite(cta, (bx + (bw - cta.width) // 2, y0 + (y1 - y0 - cta.height) // 2))
    return ov


def build(post_dir):
    spec = json.loads((post_dir / "reel.json").read_text())
    overlay = post_dir / ".overlay.png"
    build_overlay(spec).save(overlay)
    footage = ROOT / spec["footage"]
    trim = spec.get("trim")
    ss = ["-ss", str(trim[0]), "-to", str(trim[1])] if trim else []
    out = post_dir / "reel.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", *ss, "-i", str(footage), "-i", str(overlay),
        *(["-i", str(ROOT / spec["audio"])] if spec.get("audio") else
          ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]),
        "-filter_complex", "[0:v]fps=30,scale=1080:1920:force_original_aspect_ratio=increase,"
                           "crop=1080:1920[v];[v][1:v]overlay=0:0[out]",
        "-map", "[out]", "-map", "2:a", "-shortest", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k", str(out)], check=True)
    cover_t = spec.get("cover_at", 6.5) - (trim[0] if trim else 0)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(max(cover_t, 0)), "-i", str(out),
                    "-frames:v", "1", "-q:v", "2", str(post_dir / "cover.jpg")], check=True)
    overlay.unlink()
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(Path(sys.argv[1]).resolve())
