"""MidTown probe: saves what midtown.com.np shows (pages, screenshots, one or two seat maps)
so the MidTown scraper can be built from real data.

READ-ONLY: it only opens pages. It never clicks seats, "Buy" buttons or anything near payment.

Setup (once):   copy .env.example to .env and fill in YOUR MidTown login
Run:            python probe.py            (add --show to watch the browser)
Then:           zip the  probe  folder and send it.
"""
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

BASE = "https://midtown.com.np"
OUT = "probe"
HERE = os.path.dirname(os.path.abspath(__file__))

JS_SEAT_CLASSES = r"""
() => {
  const groups = {};
  for (const el of document.querySelectorAll('*')) {
    const cls = (typeof el.className === 'string') ? el.className : '';
    if (!/seat/i.test(cls) && !/seat/i.test(el.id || '')) continue;
    const key = el.tagName.toLowerCase() + '.' + cls.trim().replace(/\s+/g, '.');
    const g = groups[key] || (groups[key] = {count: 0, bg: '', text: '', title: ''});
    g.count++;
    if (!g.bg) {
      g.bg = getComputedStyle(el).backgroundColor;
      g.text = (el.innerText || '').trim().slice(0, 20);
      g.title = el.getAttribute('title') || el.getAttribute('data-status') || '';
    }
  }
  return {
    seat_like_groups: groups,
    canvas: document.querySelectorAll('canvas').length,
    svg: document.querySelectorAll('svg').length,
    prices_in_text: (document.body.innerText.match(/(?:NPR|Rs\.?)\s*[\d,]+(?:\.\d+)?/gi) || []).slice(0, 20),
    formats_in_text: [...new Set((document.body.innerText.match(/\b(2D|3D|4DX|IMAX)\b/gi) || []))]
  };
}
"""


def load_env():
    path = os.path.join(HERE, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return os.environ.get("MIDTOWN_EMAIL", ""), os.environ.get("MIDTOWN_PASSWORD", "")


def main():
    email, password = load_env()
    if not email or not password:
        sys.exit("Missing login. Copy .env.example to .env and fill in MIDTOWN_EMAIL and MIDTOWN_PASSWORD.")
    show = "--show" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    secrets = [s for s in (email, password) if s]
    log_lines, net = [], []

    def scrub(text):
        for s in secrets:
            text = text.replace(s, "REDACTED")
        return text

    def log(msg):
        print(msg)
        log_lines.append(scrub(msg))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not show)
        ctx = browser.new_context(viewport={"width": 1600, "height": 1000})
        page = ctx.new_page()

        def on_resp(r):
            try:
                if r.request.resource_type in ("xhr", "fetch"):
                    ct = r.headers.get("content-type", "")
                    body = r.text()[:20000] if ("json" in ct or "text" in ct) else ""
                    net.append({"method": r.request.method, "url": r.url, "status": r.status,
                                "content_type": ct, "body": scrub(body)})
            except Exception:
                pass

        page.on("response", on_resp)

        def dump(name):
            page.wait_for_timeout(1500)
            page.screenshot(path=f"{OUT}/{name}.png", full_page=True)
            with open(f"{OUT}/{name}.html", "w", encoding="utf-8") as f:
                f.write(scrub(page.content()))
            log(f"saved {name}  ({page.url})")

        def go(url):
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except Exception:
                pass

        def hrefs(fragment):
            return page.evaluate(
                """(frag) => [...new Set([...document.querySelectorAll('a[href*="' + frag + '"]')]
                   .map(a => a.href))]""", fragment)

        try:
            # 1. public pages
            go(BASE + "/")
            dump("1_home")
            movie_links = hrefs("/moviedetail/")
            go(BASE + "/showtimings")
            dump("2_showtimings")
            go(BASE + "/ticket-rate")
            dump("2b_ticket_rate")

            # 2. log in
            go(BASE + "/login")
            dump("3_login_page")
            page.locator('input[type="email"], input[name*="mail" i], input[id*="mail" i], input[type="text"]').first.fill(email)
            page.locator('input[type="password"]').first.fill(password)
            clicked = False
            try:
                page.get_by_role("button", name=re.compile(r"log\s*in", re.I)).first.click(timeout=4000)
                clicked = True
            except Exception:
                pass
            if not clicked:
                page.locator('input[type="password"]').first.press("Enter")
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            dump("4_after_login")
            if "login" in page.url.lower():
                log("WARNING: still on the login page - the login may have failed (wrong details, or a captcha).")

            # 3. a movie page, then its show pages (the seat maps)
            if not movie_links:
                log("no /moviedetail/ links found on the home page")
            else:
                go(movie_links[0])
                dump("5_moviedetail")
                shows = hrefs("/showdetail/")
                log(f"show pages found: {shows}")
                pick = shows[:1] + (shows[-1:] if len(shows) > 1 else [])
                for i, url in enumerate(pick, 1):
                    go(url)
                    page.wait_for_timeout(4000)
                    if "login" in page.url.lower():
                        log("seat map redirected to login -> not logged in")
                    dump(f"6_seatmap_{i}")
                    with open(f"{OUT}/6_seatmap_{i}_dom.json", "w", encoding="utf-8") as f:
                        json.dump(page.evaluate(JS_SEAT_CLASSES), f, indent=1, ensure_ascii=False)
        except Exception as e:
            log(f"ERROR: {scrub(str(e)).splitlines()[0] if str(e) else e!r}")
        finally:
            with open(f"{OUT}/network.json", "w", encoding="utf-8") as f:
                json.dump(net, f, indent=1, ensure_ascii=False)
            with open(f"{OUT}/log.txt", "w", encoding="utf-8") as f:
                f.write("\n".join(log_lines))
            browser.close()
    print(f"\nDone. Zip the '{OUT}' folder and send it.")
    print("Before sending, glance at 4_after_login.png - blur it if it shows your name or email.")


if __name__ == "__main__":
    main()
