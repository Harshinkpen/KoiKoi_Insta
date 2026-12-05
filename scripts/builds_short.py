"""Cut a short (~15 s) @koikoi_builds reel: optional intro clip + the best card moments + CTA, with music.

Usage: python scripts/builds_short.py spec.json
spec: {"out": "reel.mp4", "intro": "intro.mp4" | null, "intro_seconds": 3.45,
       "card": "card.mp4", "segments": [[16.5, 19.5], ...], "speed": 1.25,
       "hook": "text shown on top for the first seconds" | null, "hook_seconds": 3.0, "hook_emoji": "2764",
       "song": "song.m4a", "song_start": 0.0, "cta": "cta.png", "wm": "wm.png"}
Also writes <out>_no_sound.mp4 and <out>_cover.jpg.
"""
import json, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_builds_intro import font, emoji, W, H  # noqa: E402


def hook_png(text, path, cp=None):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    f = font(64, 800)
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > W - 220:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    h = 50 + 88 * len(lines)
    y0 = 230
    bw = max(d.textlength(l, font=f) for l in lines) + 110 + (80 if cp else 0)
    d.rounded_rectangle(((W - bw) / 2, y0, (W + bw) / 2, y0 + h), 44, fill=(255, 255, 255, 245))
    for i, l in enumerate(lines):
        y = y0 + 25 + i * 88
        lw = d.textlength(l, font=f)
        x = (W - lw - (80 if cp and i == len(lines) - 1 else 0)) / 2
        d.text((x, y), l, font=f, fill=(25, 10, 20))
        if cp and i == len(lines) - 1:
            e = emoji(cp, 68)
            if e: img.alpha_composite(e, (int(x + lw + 12), y + 4))
    img.save(path)


def main():
    s = json.loads(Path(sys.argv[1]).read_text())
    out = Path(s["out"]); work = out.parent
    segs = s["segments"]; speed = float(s.get("speed", 1.25))
    card_len = sum(b - a for a, b in segs) / speed
    intro = s.get("intro")
    ilen = float(s.get("intro_seconds", 0)) if intro else 0.0
    total = round(ilen + card_len, 2)
    inputs, fc, idx = [], [], 0
    if intro:
        inputs += ["-t", str(ilen), "-i", intro]; idx += 1
    inputs += ["-i", s["card"]]; ci = idx; idx += 1
    inputs += ["-loop", "1", "-i", s["cta"]]; cta = idx; idx += 1
    inputs += ["-loop", "1", "-i", s["wm"]]; wm = idx; idx += 1
    hook = s.get("hook")
    if hook:
        hp = work / "hook.png"; hook_png(hook, hp, s.get("hook_emoji")); inputs += ["-loop", "1", "-i", str(hp)]; hk = idx; idx += 1
    inputs += ["-ss", str(s.get("song_start", 0)), "-i", s["song"]]; so = idx
    parts = ""
    for i, (a, b) in enumerate(segs):
        fc.append(f"[{ci}:v]trim={a}:{b},setpts=PTS-STARTPTS[s{i}]"); parts += f"[s{i}]"
    fc.append(f"{parts}concat=n={len(segs)}:v=1:a=0,setpts=PTS/{speed},scale=1080:1920:flags=lanczos,fps=30,format=yuv420p[card]")
    fc.append(f"[card][{wm}:v]overlay=0:0[cw]")
    if intro:
        fc.append("[0:v]fps=30,scale=1080:1920,format=yuv420p[intro]")
        fc.append("[intro][cw]concat=n=2:v=1:a=0[v0]")
    else:
        fc.append("[cw]null[v0]")
    last = "v0"
    if hook:
        fc.append(f"[{last}][{hk}:v]overlay=0:0:enable='lt(t,{float(s.get('hook_seconds', 3.0))})'[vh]"); last = "vh"
    fc.append(f"[{last}][{cta}:v]overlay=0:0:enable='gte(t,{round(total - 2.6, 2)})'[v]")
    fc.append(f"[{so}:a]apad,atrim=0:{total},afade=t=in:d=0.3,afade=t=out:st={round(total - 1.0, 2)}:d=1.0[a]")
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
           "-t", str(total), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    ns = out.with_name(out.stem + "_no_sound.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "64k", "-shortest", str(ns)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s.get("cover_at", 1.5)), "-i", str(out), "-frames:v", "1",
                    "-q:v", "2", str(out.with_name(out.stem + "_cover.jpg"))], check=True)
    print("total seconds:", total)


if __name__ == "__main__":
    main()
