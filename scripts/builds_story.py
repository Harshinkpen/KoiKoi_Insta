"""Story-style @koikoi_builds reel: a few card moments, each with its own big story line on top.

Usage: python scripts/builds_story.py spec.json
spec: {"out": "reel.mp4", "card": "card.mp4", "mode": "phone" | "full", "bg_seed": 7,
       "beats": [{"a": 40.0, "b": 44.0, "speed": 1.0, "text": "line shown during this beat", "emoji": "1f97a"}, ...],
       "song": "song.m4a", "song_start": 0.0, "cta": "cta.png", "wm": "wm.png", "cover_at": 1.0}
mode "phone": card plays inside a phone frame on a blurred background, text above the phone.
mode "full": card full screen, text in a white box near the top.
Also writes <out>_no_sound.mp4 and <out>_cover.jpg.
"""
import json, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, bokeh_bg, W, H  # noqa: E402

PW, PH, PY = 720, 1280, 500  # phone screen size and top position


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + [cur]


def text_png(text, cp, path, mode):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    size = 66 if mode == "phone" else 60
    f = font(size, 800); lh = int(size * 1.32); es = int(size * 1.05)
    lines = wrap(d, text, f, W - 200 - (es if cp else 0))
    if mode == "phone":
        y0 = (PY - 30 - lh * len(lines)) // 2 + 10
        for i, l in enumerate(lines):
            last = cp and i == len(lines) - 1
            lw = d.textlength(l, font=f) + (es + 14 if last else 0)
            x = (W - lw) / 2; y = y0 + i * lh
            d.text((x + 3, y + 4), l, font=f, fill=(0, 0, 0, 140))
            d.text((x, y), l, font=f, fill=(255, 255, 255))
            if last:
                img.alpha_composite(emoji(cp, es), (int(x + d.textlength(l, font=f) + 14), int(y + 4)))
    else:
        y0 = 210; h = 46 + lh * len(lines)
        bw = max(d.textlength(l, font=f) for l in lines) + 100 + (es + 14 if cp else 0)
        d.rounded_rectangle(((W - bw) / 2, y0, (W + bw) / 2, y0 + h), 40, fill=(255, 255, 255, 245))
        for i, l in enumerate(lines):
            last = cp and i == len(lines) - 1
            lw = d.textlength(l, font=f) + (es + 14 if last else 0)
            x = (W - lw) / 2; y = y0 + 22 + i * lh
            d.text((x, y), l, font=f, fill=(25, 10, 20))
            if last:
                img.alpha_composite(emoji(cp, es), (int(x + d.textlength(l, font=f) + 14), int(y + 2)))
    img.save(path)


def phone_layers(work, seed):
    bg = bokeh_bg(seed).convert("RGBA").resize((W, H))
    bg = Image.alpha_composite(bg, Image.new("RGBA", (W, H), (20, 6, 16, 90)))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    x0 = (W - PW) // 2
    ds.rounded_rectangle((x0 - 30, PY - 26, x0 + PW + 30, PY + PH + 34), 86, fill=(0, 0, 0, 160))
    bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(bg)
    d.rounded_rectangle((x0 - 22, PY - 22, x0 + PW + 22, PY + PH + 22), 80, fill=(18, 16, 20), outline=(70, 64, 72), width=4)
    bg.convert("RGB").save(work / "phone_bg.png")
    m = Image.new("L", (PW, PH), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, PW - 1, PH - 1), 62, fill=255)
    m.save(work / "mask.png")
    isl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(isl).rounded_rectangle((W // 2 - 95, PY + 22, W // 2 + 95, PY + 74), 26, fill=(0, 0, 0, 255))
    isl.save(work / "island.png")


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    s = json.loads(Path(sys.argv[1]).read_text())
    out = Path(s["out"]); work = out.parent / (out.stem + "_work"); work.mkdir(parents=True, exist_ok=True)
    mode = s.get("mode", "phone")
    cw, ch = (PW, PH) if mode == "phone" else (W, H)
    parts, starts, t = [], [], 0.0
    for i, b in enumerate(s["beats"]):
        sp = float(b.get("speed", 1.0)); p = work / f"b{i}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(b["a"]), "-t", str(b["b"] - b["a"]), "-i", s["card"],
             "-vf", f"scale={cw}:{ch}:flags=lanczos,setsar=1,setpts=PTS/{sp},fps=30", "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", str(p)])
        starts.append(t); t += (b["b"] - b["a"]) / sp; parts.append(p)
    total = t
    (work / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts))
    cut = work / "cut.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"), "-c", "copy", str(cut)])

    inputs, fc = [], []
    if mode == "phone":
        phone_layers(work, s.get("bg_seed", 7))
        inputs += ["-loop", "1", "-i", str(work / "phone_bg.png"), "-i", str(cut), "-loop", "1", "-i", str(work / "mask.png"),
                   "-loop", "1", "-i", str(work / "island.png")]
        fc.append("[1:v][2:v]alphamerge[scr]")
        fc.append(f"[0:v][scr]overlay={(W - PW) // 2}:{PY}:shortest=1[a0]")
        fc.append("[a0][3:v]overlay=0:0[v0]")
        idx = 4
    else:
        inputs += ["-i", str(cut)]; fc.append("[0:v]null[v0]"); idx = 1
    last = "v0"
    for i, b in enumerate(s["beats"]):
        if not b.get("text"):
            continue
        tp = work / f"t{i}.png"; text_png(b["text"], b.get("emoji"), tp, mode)
        inputs += ["-loop", "1", "-i", str(tp)]
        end = starts[i + 1] if i + 1 < len(starts) else total
        fc.append(f"[{last}][{idx}:v]overlay=0:0:enable='between(t,{starts[i]:.3f},{end - 0.001:.3f})'[x{i}]")
        last = f"x{i}"; idx += 1
    if s.get("wm"):
        inputs += ["-loop", "1", "-i", s["wm"]]; fc.append(f"[{last}][{idx}:v]overlay=0:0[wm]"); last = "wm"; idx += 1
    if s.get("cta"):
        inputs += ["-loop", "1", "-i", s["cta"]]
        fc.append(f"[{last}][{idx}:v]overlay=0:0:enable='gte(t,{max(0, total - 2.6):.3f})'[ct]"); last = "ct"; idx += 1
    fc.append(f"[{last}]format=yuv420p[v]")
    ns = out.with_name(out.stem + "_no_sound.mp4")
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-t", f"{total:.3f}",
         "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-movflags", "+faststart", str(ns)])
    run(["ffmpeg", "-v", "error", "-y", "-i", str(ns), "-ss", str(s.get("song_start", 0)), "-i", s["song"],
         "-filter_complex", f"[1:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.4,afade=t=out:st={total - 1.2:.3f}:d=1.2[a]",
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(s.get("cover_at", 1.0)), "-i", str(ns), "-frames:v", "1", "-q:v", "2",
         str(out.with_name(out.stem + "_cover.jpg"))])
    print(f"total seconds: {total:.2f}")


if __name__ == "__main__":
    main()
