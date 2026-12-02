"""Realistic code-editor frames for @koikoi_builds reels (VS Code Dark+ look, JetBrains Mono, motion-blurred fast scroll).

render_sheet(code) -> (sheet, code_height); scroll_frames(sheet, h, fname, tabs, n) -> list of 1080x1920 RGBA frames.
"""
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Token

ROOT = Path(__file__).resolve().parent.parent
FD = ROOT / "assets" / "fonts"
W, H = 1080, 1920
SIZE, LH = 40, 60                 # zoomed in, like the reference
TOP, GUTTER = 150, 118            # space for title + tabs, line-number gutter
BG, GUT_BG = (30, 30, 30), (30, 30, 30)
F = {"r": ImageFont.truetype(str(FD / "JetBrainsMono-Regular.ttf"), SIZE),
     "i": ImageFont.truetype(str(FD / "JetBrainsMono-Italic.ttf"), SIZE),
     "b": ImageFont.truetype(str(FD / "JetBrainsMono-Bold.ttf"), SIZE)}
UI = ImageFont.truetype(str(FD / "PlusJakartaSans.ttf"), 26)

# VS Code "Dark+" colours
C = {"kw_ctrl": (197, 134, 192), "kw": (86, 156, 214), "fn": (220, 220, 170), "str": (206, 145, 120),
     "com": (106, 153, 85), "tag": (86, 156, 214), "comp": (78, 201, 176), "attr": (156, 220, 254),
     "num": (181, 206, 168), "txt": (212, 212, 212), "var": (156, 220, 254), "op": (212, 212, 212)}
BRACKETS = [(255, 215, 0), (218, 112, 214), (23, 159, 255)]
CTRL = {"import", "from", "export", "default", "return", "if", "else", "for", "while"}


def _style(tok, val, prev_word):
    if tok in Token.Comment:
        return C["com"], "i"
    if tok in Token.Keyword:
        return (C["kw_ctrl"] if val in CTRL else C["kw"]), ("i" if val in CTRL else "r")
    if tok in Token.Literal.String:
        return C["str"], "r"
    if tok in Token.Literal.Number:
        return C["num"], "r"
    if tok in Token.Name.Tag:
        return (C["comp"] if val[:1].isupper() else C["tag"]), "r"
    if tok in Token.Name.Attribute:
        return C["attr"], "i"
    if tok in Token.Name:
        if prev_word == "function" or val in ("useState", "useEffect", "setTimeout", "setInterval", "confetti", "map", "slice"):
            return C["fn"], "r"
        if val[:1].isupper():
            return C["comp"], "r"
        return C["var"], "r"
    return C["txt"], "r"


def render_sheet(code):
    lines = code.rstrip("\n").split("\n")
    sheet = Image.new("RGB", (W, TOP + LH * len(lines) + H), BG)
    d = ImageDraw.Draw(sheet)
    lexer = get_lexer_by_name("jsx")
    depth = 0
    cw = d.textlength("m", font=F["r"])
    for n, line in enumerate(lines):
        y = TOP + n * LH
        ind = len(line) - len(line.lstrip(" "))
        for g in range(0, ind, 2):
            gx = GUTTER + 12 + g * cw
            d.line([(gx, y - 8), (gx, y + LH - 8)], fill=(64, 64, 64), width=2)
        d.text((GUTTER - 22, y), f"{n + 1}", font=F["r"], fill=(110, 118, 129), anchor="ra")
        x = GUTTER + 12
        prev = ""
        clean = re.sub(r"[\U0001F300-\U0001FAFF☀-➿❤️]", "", line)
        for tok, val in lex(clean, lexer):
            val = val.replace("\n", "")
            if not val:
                continue
            if tok in Token.Punctuation and val.strip() in ("{", "(", "[", "}", ")", "]"):
                ch = val.strip()
                if ch in "})]":
                    depth = max(0, depth - 1)
                col, st = BRACKETS[depth % 3], "r"
                if ch in "{([":
                    depth += 1
            else:
                col, st = _style(tok, val, prev)
            d.text((x, y), val, font=F[st], fill=col)
            x += d.textlength(val, font=F[st])
            if val.strip():
                prev = val.strip()
    return sheet, LH * len(lines)


def _chrome(img, fname, tabs, line_no):
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 64), fill=(24, 24, 24))                     # title bar
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((26 + i * 40, 20, 50 + i * 40, 44), fill=c)
    d.text((W // 2, 32), "koikoi-birthday", font=UI, fill=(160, 160, 160), anchor="mm")
    d.rectangle((0, 64, W, 132), fill=(37, 37, 38))                    # tabs
    x = 0
    for t in [fname] + [t for t in tabs if t != fname]:
        tw = int(d.textlength(t, font=UI)) + 96
        active = t == fname
        d.rectangle((x, 64, x + tw, 132), fill=(30, 30, 30) if active else (45, 45, 45))
        if active:
            d.line([(x, 65), (x + tw, 65)], fill=(255, 79, 139), width=3)
        d.ellipse((x + 22, 88, x + 42, 108), outline=(97, 218, 251), width=3)  # react icon
        d.text((x + 54, 98), t, font=UI, fill=(255, 255, 255) if active else (150, 150, 150), anchor="lm")
        x += tw
    d.rectangle((0, H - 46, W, H), fill=(0, 122, 204))                 # status bar
    d.text((20, H - 23), "⎇ main", font=UI, fill="white", anchor="lm")
    d.text((W - 20, H - 23), f"Ln {line_no}, Col 12    Spaces: 2    UTF-8    JavaScript JSX    Prettier",
           font=ImageFont.truetype(str(FD / "PlusJakartaSans.ttf"), 22), fill="white", anchor="rm")
    # minimap
    d.rectangle((W - 64, 132, W, H - 46), fill=(30, 30, 30))
    for yy in range(140, H - 50, 8):
        ln = ((yy * 7919) % 37) + 6
        d.line([(W - 56, yy), (W - 56 + ln, yy)], fill=(80, 80, 95), width=3)


def _motion_blur(arr, k):
    if k < 2:
        return arr
    k = int(k)
    c = np.cumsum(np.pad(arr.astype(np.float32), ((k, 0), (0, 0), (0, 0)), mode="edge"), axis=0)
    return ((c[k:] - c[:-k]) / k).clip(0, 255).astype(np.uint8)


def scroll_frames(sheet, code_h, fname, tabs, n, speed_curve=None):
    mx = max(0, code_h - (H - TOP - 200))
    frames, prev_s = [], 0
    for i in range(n):
        u = i / max(1, n - 1)
        e = speed_curve(u) if speed_curve else (u * u * (3 - 2 * u))
        s = int(mx * e)
        crop = sheet.crop((0, s, W, s + H))
        arr = _motion_blur(np.asarray(crop), min(28, abs(s - prev_s) * 0.22))
        img = Image.fromarray(arr).convert("RGBA")
        prev_s = s
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rectangle((GUTTER, 1036, W - 64, 1036 + LH), fill=(255, 255, 255, 12))   # current line
        top = 132 + int((H - 180) * s / max(1, code_h + H))
        od.rectangle((W - 64, top, W, top + 220), fill=(255, 255, 255, 30))          # minimap viewport
        img.alpha_composite(ov)
        _chrome(img, fname, tabs, (s + 1036 - TOP) // LH + 1)
        frames.append(img)
    return frames
