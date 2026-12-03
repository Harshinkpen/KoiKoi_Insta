"""Put a card screen recording onto a laptop scene -> footage for make_laptop_reel.py.

Usage: python scripts/laptop_composite.py <recording.webm> <out.mp4> [--plate laptop-purple]
       [--start 2] [--speed 1.7]
"""
import argparse, json, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("rec"); ap.add_argument("out")
ap.add_argument("--plate", default="laptop-purple")
ap.add_argument("--start", type=float, default=2.0)
ap.add_argument("--speed", type=float, default=1.7)
ap.add_argument("--end", type=float, default=None)
ap.add_argument("--cta", default=None, help="draw this CTA onto the plate keyboard so it moves with the push-in (then use keep_cta in reel.json)")
ap.add_argument("--edges", default="0,0", help="pixels to trim from the recording's left/right and top/bottom edges, e.g. 26,4 (drops card side curtains / stray lines)")
ap.add_argument("--push", type=float, default=0.07, help="slow camera push-in over the clip (0 = none)")
a = ap.parse_args()
plate = json.loads((ROOT / "assets/plates/plates.json").read_text())[a.plate]
(tl, tr, bl, br) = plate["quad"]
tmp = Path(a.out).with_suffix(".tmp")
tmp.mkdir(exist_ok=True)
# Blank the plate's own screen first (slightly larger than the quad) so no bright edge of the
# original footage can peek out around the new card; the gap reads as the laptop's dark bezel.
from PIL import ImageFilter as _F
plate_img = Image.open(ROOT / plate["image"]).convert("RGB")
blank = Image.new("L", plate_img.size, 0)
ImageDraw.Draw(blank).polygon([tuple(tl), tuple(tr), tuple(br), tuple(bl)], fill=255)
blank = blank.filter(_F.MaxFilter(17)).filter(_F.GaussianBlur(2))
plate_img.paste(Image.new("RGB", plate_img.size, (14, 9, 14)), (0, 0), blank)
if a.cta:
    import sys; sys.path.insert(0, str(ROOT / "scripts"))
    from make_laptop_reel import build_overlay
    ov = build_overlay({"cta": a.cta, "footage_has_text": True, "cta_color": plate.get("cta_color"),
                        "cta_text_color": plate.get("cta_text_color", "black")})
    plate_img = Image.alpha_composite(plate_img.convert("RGBA"), ov).convert("RGB")
elif plate.get("cta_box"):
    # erase the plate's own burned-in CTA so it can't peek out from under ours during the push-in
    import cv2, numpy as np
    x0, y0, x1, y1 = plate["cta_box"]
    arr = cv2.cvtColor(np.array(plate_img), cv2.COLOR_RGB2BGR)
    hole = np.zeros(arr.shape[:2], np.uint8); hole[y0:y1, x0:x1] = 255
    arr = cv2.inpaint(arr, hole, 9, cv2.INPAINT_TELEA)
    plate_img = Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))
plate_path = tmp / "plate.png"
plate_img.save(plate_path)
mask = tmp / "mask.png"
m = Image.new("L", (1080, 1920), 0)
ImageDraw.Draw(m).polygon([tuple(tl), tuple(tr), tuple(br), tuple(bl)], fill=255)
m.filter(ImageFilter.GaussianBlur(1.2)).save(mask)
warped = tmp / "warped.mkv"
_lr, _tb = (int(v) for v in a.edges.split(","))
edge_crop = f"crop=iw-{2*_lr}:ih-{2*_tb}:{_lr}:{_tb}," if (_lr or _tb) else ""
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(a.start), *(["-to", str(a.end)] if a.end else []),
                "-i", a.rec, "-vf",
                f"{edge_crop}setpts=PTS/{a.speed},fps=30,scale=1080:1920,format=rgba,perspective="
                f"x0={tl[0]}:y0={tl[1]}:x1={tr[0]}:y1={tr[1]}:x2={bl[0]}:y2={bl[1]}:x3={br[0]}:y3={br[1]}"
                ":sense=destination:eval=init", "-an", "-c:v", "png", "-f", "matroska", str(warped)], check=True)
dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                      str(warped)], capture_output=True, text=True, check=True).stdout.strip()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-t", dur, "-i", str(plate_path),
                "-i", str(warped), "-loop", "1", "-t", dur, "-i", str(mask), "-filter_complex",
                "[1:v]format=rgba,eq=brightness=0.03:contrast=1.04:saturation=1.0[w];[2:v]format=gray[m];"
                "[w][m]alphamerge[wm];[0:v][wm]overlay=shortest=1,"
                # slow push-in towards the screen centre, like a handheld filmed shot
                f"scale=w='trunc(1080*(1+{a.push}*t/{dur})/2)*2':h='trunc(1920*(1+{a.push}*t/{dur})/2)*2':eval=frame,"
                f"crop=1080:1920:'(in_w-1080)*0.5':'(in_h-1920)*0.47',format=yuv420p",
                "-r", "30", "-t", dur, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", a.out],
               check=True)
for f in tmp.iterdir():
    f.unlink()
tmp.rmdir()
print(f"wrote {a.out} ({float(dur):.1f}s)")
