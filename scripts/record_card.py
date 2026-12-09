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
SKIP = re.compile(r"mute|music|sound|share|whatsapp|copy|pay|buy|create|make another|koi ?koi|replay|download|instagram|"
                  r"card|proposal|gratitude|show your|amazing him|koiflix|someone special|continue →|send one", re.I)
log = open(OUT / "steps.txt", "w")

JS_CANDIDATES = """
() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 20 && r.height > 20 && s.visibility !== 'hidden' && s.opacity !== '0' &&
           r.top >= 0 && r.bottom <= innerHeight + 5 && r.left >= 0 && r.right <= innerWidth + 5; };
  const out = [];
  document.querySelectorAll('*').forEach(el => {
    if (!vis(el)) return;
    if (getComputedStyle(el).cursor === 'grab') {
      const r = el.getBoundingClientRect();
      out.push({kind: 'grab', text: '', x: r.left + r.width / 2, y: r.top + r.height / 2, area: r.width * r.height});
    }
  });
  document.querySelectorAll('button, [role=button], a').forEach(el => {
    if (!vis(el) || el.disabled) return;
    const r = el.getBoundingClientRect();
    out.push({kind: 'button', text: (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 60),
              x: r.left + r.width / 2, y: r.top + r.height / 2, area: r.width * r.height});
  });
  if (out.filter(o => o.text).length < 1 || true) {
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

import subprocess, signal
X11 = os.environ.get("RECORD_MODE", "x11") == "x11"   # x11: real screen capture at a steady 30 fps (smooth)
FPS = int(os.environ.get("FPS", "30"))

with sync_playwright() as p:
    grab = xvfb = None
    if X11:
        # virtual display exactly the browser's size; Chrome runs headed in kiosk mode and ffmpeg
        # captures the display at a constant frame rate (no dropped or repeated frames)
        xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", f"{W}x{H}x24", "-nolisten", "tcp"])
        os.environ["DISPLAY"] = ":99"
        time.sleep(1.5)
        # persistent context so --kiosk really applies: no tab bar / address bar, page fills the screen
        ctx = p.chromium.launch_persistent_context(
            "/tmp/kk-profile", headless=False, env={**os.environ, "DISPLAY": ":99"}, no_viewport=True,
            args=["--autoplay-policy=no-user-gesture-required", "--kiosk", f"--window-size={W},{H}",
                  "--window-position=0,0", "--disable-infobars", "--hide-scrollbars", "--no-first-run",
                  "--test-type"], ignore_default_args=["--enable-automation"])
        b = None
    else:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        ctx = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                            record_video_dir=str(OUT), record_video_size={"width": W, "height": H})
    # visible mouse cursor (headless recordings don't draw one) so clicks look like a real person
    ctx.add_init_script("""
      (() => {
        const add = () => {
          if (document.getElementById('__kk_cursor')) return;
          const c = document.createElement('div'); c.id = '__kk_cursor';
          c.innerHTML = '<svg width="22" height="30" viewBox="0 0 22 30"><path d="M1 1 L1 24 L7 18 L11 28 L15 26 L11 17 L19 17 Z" fill="white" stroke="black" stroke-width="1.6"/></svg>';
          Object.assign(c.style, {position:'fixed', left:'-50px', top:'-50px', zIndex:2147483647, pointerEvents:'none',
                                  transition:'transform 0.08s', filter:'drop-shadow(0 1px 2px rgba(0,0,0,.4))'});
          document.documentElement.appendChild(c);
          addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
          addEventListener('mousedown', () => c.style.transform = 'scale(0.85)', true);
          addEventListener('mouseup', () => c.style.transform = 'scale(1)', true);
        };
        document.readyState === 'loading' ? addEventListener('DOMContentLoaded', add) : add();
      })();
    """)
    if os.environ.get("SCRIPT", "").strip().startswith("kkauto"):
        # cards that ship a built-in auto-play (window.KKAUTO) play themselves start to finish
        ctx.add_init_script("window.KKAUTO = true;")
    page = ctx.pages[0] if X11 and ctx.pages else ctx.new_page()
    if X11:
        page.goto("about:blank"); time.sleep(0.5)
        grab = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-draw_mouse", "0",
                                 "-framerate", str(FPS), "-video_size", f"{W}x{H}", "-i", ":99.0",
                                 "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", "-pix_fmt", "yuv420p",
                                 str(OUT / "card.mp4")], stdin=subprocess.PIPE)
    t0 = time.time()
    page.goto(URL, wait_until="load", timeout=90000)
    page.mouse.move(W * 0.7, H * 0.8)
    SCRIPT = os.environ.get("SCRIPT", "").strip()
    if SCRIPT:
        # scripted play, e.g. "wait:8;click:step inside;wait:5;click:open the doors;hold:6".
        # click waits (up to 20s) for a visible element whose text matches, searching inside shadow roots too.
        FIND = """(rx) => { const re = new RegExp(rx, 'i'); let best = null;
          const walk = root => root.querySelectorAll('*').forEach(el => {
            if (el.shadowRoot) walk(el.shadowRoot);
            const t = (el.innerText || el.textContent || '').trim(); if (!t || t.length > 80 || !re.test(t)) return;
            const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
            if (r.width < 10 || r.height < 10 || r.bottom < 0 || r.top > innerHeight || s.visibility === 'hidden' || +s.opacity < 0.3) return;
            if (!best || r.width * r.height < best.a) best = {x: r.left + r.width / 2, y: r.top + r.height / 2, a: r.width * r.height};
          }); walk(document); return best; }"""
        for step in SCRIPT.split(";"):
            kind, _, arg = step.strip().partition(":")
            if kind == "kkauto":
                continue
            if kind == "wait" or kind == "hold":
                page.wait_for_timeout(int(float(arg) * 1000))
            elif kind == "key":
                # "key:ArrowDown" - press a key (step-by-step cards that move on arrow keys)
                page.mouse.move(W / 2, H * 0.9)
                page.keyboard.press(arg or "ArrowDown")
                log.write(f"{time.time()-t0:5.1f}s key {arg}\n")
            elif kind == "glideto":
                # "glideto:REGEX:SECONDS": smooth-scroll until the first element matching REGEX sits
                # ~18% from the top of the window (section headings line up at any window size)
                rx_s, _, secs = arg.rpartition(":")
                rx = re.compile(rx_s, re.I); bb = None
                for fr in page.frames:
                    try:
                        loc = fr.get_by_text(rx)
                        for i in range(min(loc.count(), 6)):
                            b2 = loc.nth(i).bounding_box()
                            if b2 and b2["height"] > 0:
                                bb = b2; break
                    except Exception:
                        pass
                    if bb: break
                if not bb:
                    log.write(f"{time.time()-t0:5.1f}s glideto not found: {rx_s}\n"); continue
                dy = bb["y"] - H * 0.18
                n = max(1, int(float(secs or 2) * 30))
                page.mouse.move(W / 2, H / 2)
                for _ in range(n):
                    page.mouse.wheel(0, dy / n); page.wait_for_timeout(33)
                log.write(f"{time.time()-t0:5.1f}s glideto '{rx_s}' {dy:.0f}px\n")
            elif kind == "glide":
                # smooth scroll: "glide:PIXELS:SECONDS" in small wheel steps at ~30 steps/s
                px, _, secs = arg.partition(":")
                n = max(1, int(float(secs or 1) * 30)); stepy = float(px) / n
                page.mouse.move(W / 2, H / 2)
                for _ in range(n):
                    page.mouse.wheel(0, stepy); page.wait_for_timeout(33)
            elif kind == "jsclick":
                # "jsclick:REGEX" - click via JS in whichever frame has a matching button/text (moving targets)
                JS = """(rx) => { const re = new RegExp(rx, 'i');
                  const els = [...document.querySelectorAll('button,[role=button],a,div,span,li,p')]
                    .filter(e => re.test((e.innerText || '').trim()) && (e.innerText || '').trim().length < 80);
                  if (!els.length) return false; els.sort((a, b) => a.innerText.length - b.innerText.length);
                  const e = els[0]; const r = e.getBoundingClientRect();
                  const o = {bubbles: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, pointerId: 1, isPrimary: true};
                  for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup']) e.dispatchEvent(new (t.startsWith('pointer') ? PointerEvent : MouseEvent)(t, o));
                  e.click(); return true; }"""
                ok = False
                for fr in page.frames:
                    try:
                        if fr.evaluate(JS, arg):
                            ok = True; break
                    except Exception:
                        pass
                log.write(f"{time.time()-t0:5.1f}s jsclick {arg} {'ok' if ok else 'not found'}\n")
            elif kind == "scratch":
                # "scratch:X1:X2:Y" zig-zag drag across a scratch card between X1 and X2 around height Y
                x1, x2, y = (float(v) for v in arg.split(":")[:3])
                page.mouse.move(x1, y - 25, steps=6); page.mouse.down()
                for k in range(7):
                    page.mouse.move(x2 if k % 2 == 0 else x1, y - 25 + k * 8, steps=10)
                page.mouse.up()
                log.write(f"{time.time()-t0:5.1f}s scratch {x1:.0f}-{x2:.0f} @ {y:.0f}\n")
            elif kind in ("pressxy", "clickxy"):
                # "pressxy:X:Y:SECONDS" press-and-hold at viewport coords; "clickxy:X:Y" plain click there
                parts = arg.split(":")
                x, y = float(parts[0]), float(parts[1])
                page.mouse.move(x, y, steps=8)
                if kind == "clickxy":
                    page.mouse.click(x, y)
                else:
                    page.mouse.down(); page.wait_for_timeout(int(float(parts[2] if len(parts) > 2 else 2) * 1000)); page.mouse.up()
                log.write(f"{time.time()-t0:5.1f}s {kind} {x:.0f},{y:.0f}\n")
            elif kind == "scroll":
                for _ in range(int(arg or 1)):
                    page.mouse.wheel(0, 120); page.wait_for_timeout(60)
            elif kind == "click":
                hit = None
                rx = re.compile(arg, re.I)
                for _ in range(40):
                    # search every frame (cards can render inside an iframe); Playwright pierces open shadow roots.
                    # prefer real buttons, then the smallest visible text match; positions must stay put for 0.4s
                    found = []
                    for fr in page.frames:
                        for loc in (fr.get_by_role("button", name=rx), fr.get_by_role("link", name=rx), fr.get_by_text(rx)):
                            try:
                                for i in range(min(loc.count(), 8)):
                                    el = loc.nth(i)
                                    if not el.is_visible():
                                        continue
                                    bb = el.bounding_box()   # main-page coordinates
                                    if bb and 5 < bb["width"] < W * 0.8 and 0 <= bb["y"] and bb["y"] + bb["height"] <= H:
                                        found.append((bb["width"] * bb["height"], bb))
                            except Exception:
                                pass
                        if found: break
                    if found:
                        bb = min(found, key=lambda f: f[0])[1]
                        page.wait_for_timeout(400)
                        hit = {"x": bb["x"] + bb["width"] / 2, "y": bb["y"] + bb["height"] / 2}
                        break
                    page.wait_for_timeout(500)
                if not hit:
                    log.write(f"{time.time()-t0:5.1f}s not found: {arg}\n"); continue
                page.wait_for_timeout(600)
                page.mouse.move(hit["x"], hit["y"], steps=18); page.wait_for_timeout(350)
                page.mouse.click(hit["x"], hit["y"])
                log.write(f"{time.time()-t0:5.1f}s click '{arg}' at {int(hit['x'])},{int(hit['y'])}\n")
            log.flush()
        MAX_SECONDS = 0   # skip the automatic player below
    seen_same = 0
    last = None
    last_kind = None
    while time.time() - t0 < MAX_SECONDS:
        page.wait_for_timeout(int((0.75 if last_kind == "pointer" else PAUSE) * 1000))
        # let photos finish loading before moving on (headless CDN loads can lag)
        for _ in range(16):
            if page.evaluate("() => [...document.images].filter(i => i.getBoundingClientRect().width > 60)"
                             ".every(i => i.complete && i.naturalWidth > 0)"):
                break
            page.wait_for_timeout(500)
        if page.evaluate("() => /remember these|memories|photos/i.test(document.body.innerText)"):
            page.wait_for_timeout(900)  # linger a little on the photo scene
        cands = [c for c in page.evaluate(JS_CANDIDATES) if not SKIP.search(c["text"] or "")]
        # ignore tiny corner icons (logo / mute) and prefer labelled, central, large targets
        cands = [c for c in cands if not (c["y"] < 80 and (c["x"] < 120 or c["x"] > 1320))]
        if "/p/" not in page.url:
            log.write(f"left the card ({page.url}), stopping\n"); break
        grabs = [c for c in cands if c["kind"] == "grab"]
        if grabs:
            g = grabs[0]
            page.mouse.move(g["x"], g["y"], steps=10); page.mouse.down()
            page.mouse.move(g["x"], min(H - 5, g["y"] + 140), steps=30); page.wait_for_timeout(250); page.mouse.up()
            log.write(f"{time.time()-t0:5.1f}s drag grab element at {int(g['x'])},{int(g['y'])}\n"); last = None; continue
        if not cands:
            body = (page.inner_text("body") or "").lower()
            # 1) a button hidden below the fold: scroll to it
            if page.evaluate("() => document.scrollingElement.scrollHeight - innerHeight - scrollY > 20 || "
                             "[...document.querySelectorAll('*')].some(e => e.scrollHeight - e.clientHeight > 20 && "
                             "/(auto|scroll)/.test(getComputedStyle(e).overflowY) && e.scrollTop + e.clientHeight < e.scrollHeight - 20)"):
                page.mouse.move(W / 2, H * 0.6); page.mouse.wheel(0, 350)
                log.write(f"{time.time()-t0:5.1f}s scroll down for hidden button\n"); continue
            # 2) scenes that continue on a tap anywhere
            if re.search(r"tap anywhere|click anywhere|make a wish|tap to continue", body):
                page.mouse.move(W / 2, H * 0.55, steps=10); page.mouse.click(W / 2, H * 0.55)
                log.write(f"{time.time()-t0:5.1f}s tap anywhere\n"); seen_same = 0; continue
            # 3) swipeable photo strips
            if re.search(r"swipe", body):
                page.mouse.move(W * 0.62, H / 2); page.mouse.down(); page.mouse.move(W * 0.38, H / 2, steps=15); page.mouse.up()
                log.write(f"{time.time()-t0:5.1f}s swipe\n"); continue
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
        last_kind = c["kind"]
        log.write(f"{time.time()-t0:5.1f}s click {c['kind']} '{c['text']}' at {int(c['x'])},{int(c['y'])}\n")
        log.flush()
        if STOP_AFTER.search(c["text"] or ""):
            log.write(f"final scene after '{c['text']}', holding {END_HOLD}s\n")
            page.wait_for_timeout(int(END_HOLD * 1000))
            break
    page.wait_for_timeout(500)
    if X11:
        grab.stdin.write(b"q"); grab.stdin.flush(); grab.wait(timeout=60)
        ctx.close(); xvfb.send_signal(signal.SIGTERM)
    else:
        video = page.video.path()
        ctx.close(); b.close()
        Path(video).rename(OUT / "card.webm")
log.close()
