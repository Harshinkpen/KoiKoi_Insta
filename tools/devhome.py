import re
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path("out"); OUT.mkdir(exist_ok=True); log = open(OUT / "home.txt", "w")
with sync_playwright() as pw:
    b = pw.chromium.launch(); ctx = b.new_context(viewport={"width": 1280, "height": 900}); p = ctx.new_page()
    for url in ("https://dev.koikoiapp.com/", "https://dev.koikoiapp.com/login", "https://dev.koikoiapp.com/credits",
                "https://dev.koikoiapp.com/account", "https://dev.koikoiapp.com/dashboard"):
        try:
            p.goto(url, wait_until="networkidle", timeout=45000)
        except Exception as e:
            log.write(f"\n===== {url} failed {type(e).__name__}\n"); continue
        log.write(f"\n===== {url} -> {p.url}\n{p.inner_text('body')[:1200]}\n--- links/buttons ---\n")
        for el in p.query_selector_all("a, button")[:80]:
            try:
                t = (el.inner_text() or "").strip().replace("\n", " ")[:50]; h = el.get_attribute("href") or ""
                if t or h: log.write(f"  {t!r} {h}\n")
            except Exception: pass
        p.screenshot(path=str(OUT / (re.sub(r'\W+', '_', url)[-20:] + ".png")))
    b.close()
log.close()
