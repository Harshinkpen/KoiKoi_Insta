"""Scripted browser for the Koi Koi dev site (runs on GitHub Actions; the dev site isn't reachable elsewhere).

STEPS env = JSON list of actions, run in order on a 1440x900 desktop viewport:
  {"goto": url} {"click": "visible text or css"} {"fill": ["css or label", "value"]}
  {"press": "Enter"} {"wait": ms} {"shot": "name"} {"scroll": px} {"upload": ["css", "path"]}
  {"record": true}  (put first: records the whole session to out/video.webm)
After every step the page URL, visible text (trimmed) and clickable elements go to out/log.txt.
Never pays: any step whose text mentions pay/checkout is refused unless ALLOW_PAY=1.
"""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("out"); OUT.mkdir(exist_ok=True)
steps = json.loads(os.environ.get("STEPS", "[]"))
log = open(OUT / "log.txt", "w")
PAY = re.compile(r"\b(pay|checkout|place order|buy now|confirm payment)\b", re.I)


def describe(page, label):
    log.write(f"\n===== {label} | {page.url}\n")
    try:
        txt = page.inner_text("body")[:2500]
    except Exception:
        txt = ""
    log.write(txt + "\n--- clickable ---\n")
    for el in page.query_selector_all("a, button, input, textarea, select, [role=button], label")[:120]:
        try:
            if not el.is_visible():
                continue
            tag = el.evaluate("e => e.tagName.toLowerCase()")
            attrs = el.evaluate("e => ({id:e.id, name:e.name||'', type:e.type||'', ph:e.placeholder||'', href:e.getAttribute('href')||''})")
            log.write(f"{tag} '{(el.inner_text() or '').strip()[:60]}' {attrs}\n")
        except Exception:
            pass
    log.flush()


def locate(page, target):
    if target.startswith(("#", ".", "[", "input", "textarea", "button", "text=", "xpath=")):
        return page.locator(target).first
    loc = page.get_by_text(target, exact=False)
    return loc.first if loc.count() else page.get_by_label(target).first


with sync_playwright() as p:
    record = steps and steps[0].get("record")
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1,
                        record_video_dir=str(OUT) if record else None,
                        record_video_size={"width": 1440, "height": 900} if record else None)
    page = ctx.new_page()
    for i, st in enumerate(steps):
        try:
            if "goto" in st:
                page.goto(st["goto"], wait_until="networkidle", timeout=60000)
            elif "click" in st:
                if PAY.search(st["click"]) and os.environ.get("ALLOW_PAY") != "1":
                    log.write(f"REFUSED payment click: {st['click']}\n"); break
                locate(page, st["click"]).click(timeout=15000)
            elif "fill" in st:
                locate(page, st["fill"][0]).fill(st["fill"][1], timeout=15000)
            elif "upload" in st:
                page.locator(st["upload"][0]).first.set_input_files(st["upload"][1])
            elif "press" in st:
                page.keyboard.press(st["press"])
            elif "scroll" in st:
                page.mouse.wheel(0, st["scroll"])
            elif "wait" in st:
                page.wait_for_timeout(st["wait"])
            if "shot" in st:
                page.screenshot(path=str(OUT / f"{i:02d}-{st['shot']}.png"), full_page=st.get("full", False))
            if not st.get("quiet"):
                page.wait_for_timeout(800)
                describe(page, f"step {i} {json.dumps(st)[:80]}")
        except Exception as e:
            log.write(f"STEP {i} FAILED {st}: {e}\n")
            page.screenshot(path=str(OUT / f"{i:02d}-error.png"))
            describe(page, f"error at step {i}")
            break
    ctx.close(); b.close()
log.close()
