"""Walk the dev.koikoiapp.com birthday wizard with sensible answers; stop before any payment."""
import os, re
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("out"); OUT.mkdir(exist_ok=True)
NAME, FROM = os.environ.get("NAME", "Diya"), os.environ.get("FROM", "Gaurav")
MSG = f"Happy Birthday, {NAME}! You make every single day better just by being in it. Here's to your best year yet ❤️"
MEMORY = "That evening on the terrace when we talked till 3am"
LETTER = (f"Happy Birthday, {NAME} ❤️ I wanted to make you something that's only yours. "
          "Thank you for the late-night calls, the silly fights that end in laughs, and for being my calm on the "
          "loud days. You make even the most boring Monday feel like a date. I can't wait to see everything this year "
          f"brings you, and I'll be right there cheering the loudest. Love you always. — {FROM}")
BALLOON_IDEAS = ["You make me want to be a better version", "You still give me butterflies",
                 "You make ordinary plans feel", "You notice the small things"]
PAY = re.compile(r"(unlock your private link|pay now|checkout|place order|₹\s?\d|\$\d)", re.I)
log = open(OUT / "log.txt", "w")


def body(p):
    try:
        return p.inner_text("body")[:1800]
    except Exception:
        return ""


def fill_inputs(p):
    for el in p.query_selector_all("input:visible, textarea:visible"):
        try:
            t = el.get_attribute("type") or "text"
            if t in ("file", "submit", "button", "checkbox", "radio", "hidden"):
                continue
            if (el.input_value() or "").strip():
                continue
            ph = (el.get_attribute("placeholder") or "").lower()
            lab = el.evaluate("e => (e.closest('label') || e.parentElement || {}).innerText || ''").lower()[:120]
            s = ph + " " + lab
            if "date" in t or "date" in s:
                continue
            if "age" in s or t == "number":
                el.fill("22"); log.write("  filled age -> 22\n"); continue
            if any(k in s for k in ("your name", "from you", "your first", "sender", "signed", "from")):
                v = FROM
            elif "name" in s or "who" in s or "nick" in s:
                v = NAME
            elif el.evaluate("e => e.tagName") == "TEXTAREA":
                v = MSG
            else:
                v = MEMORY
            el.fill(v)
            log.write(f"  filled [{ph[:40]} | {lab[:40]!r}] -> {v[:30]}\n")
        except Exception as e:
            log.write(f"  fill error {type(e).__name__}\n")


with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 430, "height": 900}, device_scale_factor=2)
    p = ctx.new_page()
    p.goto("https://dev.koikoiapp.com/birthday", wait_until="networkidle", timeout=60000)
    choices = ["Partner", "Girlfriend"]
    for step in range(14):
        p.wait_for_timeout(1200)
        txt = body(p)
        p.screenshot(path=str(OUT / f"{step:02d}.png"), full_page=True)
        log.write(f"\n===== round {step} | {p.url}\n{txt[:900]}\n")
        if PAY.search(txt):
            log.write("STOP: payment screen reached\n")
            break
        for c in list(choices):
            try:
                loc = p.get_by_role("button", name=re.compile(re.escape(c)))
                if loc.count() and loc.first.is_visible():
                    loc.first.click(); log.write(f"  chose {c}\n"); choices.remove(c); p.wait_for_timeout(400)
            except Exception:
                pass
        low = txt.lower()
        if "fill their balloons" in low:
            for idea in BALLOON_IDEAS:
                try:
                    p.get_by_role("button", name=re.compile(re.escape(idea))).first.click(timeout=5000)
                    log.write(f"  balloon idea: {idea}\n"); p.wait_for_timeout(300)
                except Exception as e:
                    log.write(f"  balloon idea failed {type(e).__name__}\n")
        elif "birthday letter" in low:
            try:
                ta = p.locator("textarea:visible").first
                ta.fill(LETTER); log.write("  letter written\n")
            except Exception as e:
                log.write(f"  letter failed {type(e).__name__}\n")
        else:
            fill_inputs(p)
        clicked = False
        for label in ("Next", "Continue", "Start the surprise", "Do this later", "Skip", "Looks good", "Preview",
                      "Create", "Done", "Save", "Use this", "Generate", "Write it", "Bring it all to life", "→"):
            loc = p.get_by_role("button", name=re.compile(label, re.I))
            try:
                if loc.count() and loc.first.is_visible() and loc.first.is_enabled():
                    if PAY.search(loc.first.inner_text()):
                        continue
                    loc.first.click(); log.write(f"  clicked {label}\n"); clicked = True
                    break
            except Exception:
                pass
        if not clicked:
            btns = [x.inner_text().strip()[:40] for x in p.query_selector_all("button:visible")][:30]
            log.write(f"  no next button. visible buttons: {btns}\n")
            break
    b.close()
log.close()
