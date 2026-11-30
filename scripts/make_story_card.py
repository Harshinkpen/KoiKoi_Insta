"""Interactive "question" story card in Koi Koi brand style (1080x1920 JPEG).

Usage: python scripts/make_story_card.py stories/<id>
Reads stories/<id>/card.json:
  {"theme": "plum" | "yellow" | "pink" | "cream",
   "question": "Fight ke baad *sorry* pehle kaun bolta hai? 🥺",   (*word* = accent colour)
   "options": ["Main 🙋‍♀️", "Woh 🙋‍♂️"],                           (2-4)
   "cta": "Reply 1 or 2 👇"}
Writes stories/<id>/card.jpg. People answer by replying to the story; scripts/engage.py
answers those replies with a warm line + the card link.
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_reel as R            # brand fonts, colours, gradient, logo chrome
import make_laptop_reel as L     # text with colour emoji

W, H, PAD = 1080, 1920, 96


def wrap_runs(text, f, max_w):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if f.getlength(trial.replace("*", "")) > max_w and cur:
            lines.append(cur); cur = w
        else:
            cur = trial
    lines.append(cur)
    return lines


def build(d):
    spec = json.loads((d / "card.json").read_text())
    theme = R.THEMES[spec.get("theme", "plum")]
    img = R.gradient(theme["stops"]).convert("RGBA")
    img.alpha_composite(R.render_chrome(theme), (0, 0))
    draw = ImageDraw.Draw(img)
    # question (emoji at the end are drawn separately)
    q = spec["question"]
    parts = [p for p in L.EMOJI_RE.split(q) if p]
    text = "".join(p for p in parts if not L.EMOJI_RE.fullmatch(p)).strip()
    emoji = "".join(p for p in parts if L.EMOJI_RE.fullmatch(p))
    f = R.F_HEAD(104)
    lines = wrap_runs(text, f, W - 2 * PAD)
    y = 470
    for line in lines:
        x = PAD
        for t, acc in R.parse_runs(line):
            draw.text((x, y), t, font=f, fill=theme["accent"] if acc else theme["ink"])
            x += f.getlength(t)
        y += 124
    if emoji:
        e = L.text_with_emoji(emoji, f, theme["ink"], 96)
        img.alpha_composite(e, (PAD, y + 10)); y += 130
    # options as pills
    y += 60
    fo = R.F_SUB(56, 700)
    for i, opt in enumerate(spec["options"], 1):
        pill = Image.new("RGBA", (W - 2 * PAD, 150), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill)
        bg = (255, 255, 255, 235) if spec.get("theme", "plum") != "plum" else (255, 255, 255, 40)
        pd.rounded_rectangle((0, 0, pill.width - 1, 149), radius=75, fill=bg,
                             outline=R.hex2rgb(theme["accent"]) + (255,), width=4)
        num = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
        ImageDraw.Draw(num).ellipse((0, 0, 95, 95), fill=R.hex2rgb(theme["cta_bg"]) + (255,))
        ImageDraw.Draw(num).text((48, 50), str(i), font=R.F_SUB(52, 800), fill=theme["cta_fg"], anchor="mm")
        pill.alpha_composite(num, (27, 27))
        label = L.text_with_emoji(opt, fo, theme["ink"], 58)
        pill.alpha_composite(label, (150, (150 - label.height) // 2))
        img.alpha_composite(pill, (PAD, y)); y += 185
    # CTA in handwriting
    cta = L.text_with_emoji(spec.get("cta", "Reply 1 or 2 👇"), R.F_NOTE(92), theme["note"], 80)
    img.alpha_composite(cta, ((W - cta.width) // 2, max(y + 60, 1500)))
    img.convert("RGB").save(d / "card.jpg", quality=92)
    print(f"wrote {d / 'card.jpg'}")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
