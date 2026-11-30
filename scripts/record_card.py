"""Record a Koi Koi card playing on a desktop screen (runs on GitHub Actions).

Usage: CARD_URL=https://dev.koikoiapp.com/p/xxxx python scripts/record_card.py
Writes out/card.webm (VIEWPORT, default 1152x720) and out/steps.txt. Plays the card like a person: waits for each
scene's animation, then clicks the main button (or the main clickable thing, e.g. an envelope).
Never clicks share / WhatsApp / payment / "make another" buttons.
"""
import os, re, time
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path("out"); OUT.mkdir(exist_ok=True)
URL = os.environ["CARD_URL"]
MAX_SECONDS = int(os.environ.get("MAX_SECONDS", "75"))
PAUSE = float(os.environ.get("PAUSE", "3.2"))
W, H = (int(v) for v in os.environ.get("VIEWPORT", "1152x720").split("x"))  # smaller = bigger content on the laptop
STOP_AFTER = re.compile(os.environ.get("STOP_AFTER", r"forgive|yes|accept|open my gift"), re.I)
END_HOLD = float(os.environ.get("END_HOLD", "7"))
SKIP = re.compile(r"mute|music|sound|share|whatsapp|copy|pay|buy|create|make another|koi ?koi|replay|download|instagram", re.I)
log = open(OUT / "steps.txt", "w")

JS_CANDIDATES = """
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 20 && r.height > 20 && s.visibility !== 'hidden' && s.opacity !== '0' &&
           r.top >= 0 && r.bottom <= innerHeight + 5 && r.left >= 0 && r.right <= innerWidth + 5; };
  const out = [];
  document.querySelectorAll('button, [role=button], a').forEach(el => {
    if (!vis(el) || el.disabled) return;
    const r = el.getBoundingClientRect();
    out.push({kind: 'button', text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 60),
              x: r.left + r.width / 2, y: r.top + r.height / 2, area: r.width * r.height});
  });
  if (!out.filter(o => o.text).length) {
    document.querySelectorAll('div, img, svg, span').forEach(el => {
      if (!vis(el) || getComputedStyle(el).cursor !== 'pointer') return;
      const r = el.getBoundingClientRect();
      out.push({kind: 'pointer', text: (el.innerText || el.getAttribute('alt') || '').trim().slice(0, 60),
                x: r.left + r.width / 2, y: r.top + r.height / 2, area: r.width * r.height});
    });
  }
  return out;
}
"""

with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                        record_video_dir=str(OUT), record_video_size={"width": W, "height": H})
    page = ctx.new_page()
    t0 = time.time()
    page.goto(URL, wait_until="load", timeout=90000)
    seen_same = 0
    last = None
    while time.time() - t0 < MAX_SECONDS:
        page.wait_for_timeout(int(PAUSE * 1000))
        cands = [c for c in page.evaluate(JS_CANDIDATES) if not SKIP.search(c["text"] or "")]
        # ignore tiny corner icons (logo / mute) and prefer labelled, central, large targets
        cands = [c for c in cands if not (c["y"] < 80 and (c["x"] < 120 or c["x"] > 1320))]
        if not cands:
            log.write(f"{time.time()-t0:5.1f}s no target\n"); seen_same += 1
            if seen_same >= 4:
                break
            continue
        c = sorted(cands, key=lambda c: (not c["text"], -c["area"]))[0]
        key = (c["text"], round(c["x"]), round(c["y"]))
        seen_same = seen_same + 1 if key == last else 0
        if seen_same >= 3:
            log.write(f"{time.time()-t0:5.1f}s stuck on {c}\n"); break
        last = key
        page.mouse.move(c["x"], c["y"], steps=12)
        page.wait_for_timeout(350)
        page.mouse.click(c["x"], c["y"])
        log.write(f"{time.time()-t0:5.1f}s click {c['kind']} '{c['text']}' at {int(c['x'])},{int(c['y'])}\n")
        log.flush()
        if STOP_AFTER.search(c["text"] or ""):
            log.write(f"final scene after '{c['text']}', holding {END_HOLD}s\n")
            page.wait_for_timeout(int(END_HOLD * 1000))
            break
    page.wait_for_timeout(500)
    video = page.video.path()
    ctx.close(); b.close()
    Path(video).rename(OUT / "card.webm")
log.close()
