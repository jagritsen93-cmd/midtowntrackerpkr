"""Reads midtown.com.np with a real browser (Playwright).
  discover()  public /showtimings page: every date tab -> movies, format, hall, time, show id
  capture()   logged-in /showdetail/<id> seat map: reads the seats straight from the page HTML
It only ever OPENS pages. It never clicks seats or anything near booking/payment."""
import os
import re

from playwright.sync_api import sync_playwright

import config
import datastore as ds

JS_TABS = """() => [...new Map([...document.querySelectorAll('.ta-showDays')]
    .map(e => [e.getAttribute('value'), e.innerText.trim()])).entries()]"""

JS_CARDS = """() => [...document.querySelectorAll('.ta-st-movie-item')].map(c => ({
    title: (c.querySelector('.ta-movie-name h2') || {}).innerText || '',
    poster: (c.querySelector('.ta-st-movie-img img') || {}).src || '',
    head: [...c.querySelectorAll('.ta-std-head-item')].map(e => e.innerText.trim()),
    shows: [...c.querySelectorAll('.ta-st-show-list li')].map(li => ({
        hall: (li.querySelector('.ta-screename-audi') || {}).innerText || '',
        time: (li.querySelector('a') || {}).innerText || '',
        href: (li.querySelector('a') || {}).getAttribute ? li.querySelector('a').getAttribute('href') : '',
        cls: li.className}))}))"""

JS_SEATMAP = """() => {
  const seats = [...document.querySelectorAll('.ta-seatarrangment')]
    .filter(e => (e.getAttribute('data-seatno') || '').trim())
    .map(e => ({state: [...e.classList].find(c => c.startsWith('ta-') && c !== 'ta-seatarrangment') || '',
                type: e.getAttribute('data-seattypeid') || ''}));
  const legend = [...document.querySelectorAll('.ta-seattypname-title')].map(t => {
    const box = t.closest('li') || t.parentElement;
    return {name: t.innerText.replace(/[()]/g, '').trim(),
            price: ((box.querySelector('.ta-seatPrice') || {}).innerText || '')};
  });
  const b = document.querySelector('.ta-seatlayout-banner-body');
  return {seats, legend, banner: b ? b.innerText : ''};
}"""


class LoginError(RuntimeError):
    """Problem with the MidTown login itself (not with one show)."""


ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def _load_env():
    path = ENV_PATH
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    return os.environ.get("MIDTOWN_EMAIL", ""), os.environ.get("MIDTOWN_PASSWORD", "")


def _price(text):
    m = re.search(r"([\d,]+(?:\.\d+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else 0.0


def parse_seatmap(raw):
    """Pure function (testable offline): raw page data -> seats, legend with numeric prices, header fields."""
    banner = re.sub(r"\s+", " ", raw.get("banner", ""))
    date = re.search(r"(\d{4}-\d{2}-\d{2})", banner)
    tm = re.search(r"(\d{1,2}:\d{2}\s*[AP]M)", banner, re.I)
    hall = re.search(r"->\s*([A-Za-z0-9 ]+?)\s*\d{4}-", banner)
    return {"seats": raw["seats"],
            "legend": [{"name": l["name"], "price": _price(l["price"])} for l in raw["legend"]],
            "date": date.group(1) if date else "", "time": ds.norm_time(tm.group(1)) if tm else "",
            "hall": hall.group(1).strip() if hall else ""}


def parse_cards(cards, date):
    """Pure function (testable offline): showtimings cards for one date -> movies + shows."""
    movies, shows = {}, []
    for c in cards:
        title = ds.clean_title(c["title"])
        if not title:
            continue
        slug = ds.slugify(title)
        fmt = next((h for h in c["head"] if re.fullmatch(r"(2D|3D|4DX|IMAX(?: 3D)?)", h, re.I)), "").upper()
        movies[slug] = {"title": title, "poster_url": c["poster"]}
        for s in c["shows"]:
            m = re.search(r"/showdetail/(\d+)", s.get("href") or "")
            if not m or not s["time"].strip():
                continue
            shows.append({"movie": title, "slug": slug, "date": date, "time": s["time"].strip(),
                          "show_id": int(m.group(1)), "hall": s["hall"].strip(), "fmt": fmt})
    return {"movies": movies, "shows": shows}


class Scraper:
    def __init__(self, headless=None, log=print):
        self.headless = config.HEADLESS if headless is None else headless
        self.log = log

    def __enter__(self):
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(headless=self.headless)
        state = config.AUTH_FILE if os.path.exists(config.AUTH_FILE) else None
        self.ctx = self.browser.new_context(viewport=config.VIEWPORT, storage_state=state)
        return self

    def __exit__(self, *exc):
        try:
            self.browser.close()
        finally:
            self.pw.stop()

    def _go(self, page, url):
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass

    # ---------------------------------------------------------------- login
    def login(self):
        email, password = _load_env()
        if not email or not password:
            raise LoginError(f"no login found. Put MIDTOWN_EMAIL and MIDTOWN_PASSWORD in this file: {ENV_PATH}")
        page = self.ctx.new_page()
        try:
            self._go(page, config.SITE_URL + "/login")
            page.locator('input[type="email"], input[name*="mail" i], input[id*="mail" i], input[type="text"]').first.fill(email)
            page.locator('input[type="password"]').first.fill(password)
            try:
                page.get_by_role("button", name=re.compile(r"log\s*in", re.I)).first.click(timeout=4000)
            except Exception:
                page.locator('input[type="password"]').first.press("Enter")
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            if "login" in page.url.lower():
                raise LoginError("login failed (wrong details, or a captcha)")
            os.makedirs(os.path.dirname(config.AUTH_FILE), exist_ok=True)
            self.ctx.storage_state(path=config.AUTH_FILE)
            self.log("logged in to MidTown")
        finally:
            page.close()

    # ---------------------------------------------------------------- discovery (public page)
    def discover(self):
        page = self.ctx.new_page()
        movies, shows, seen = {}, [], set()
        try:
            self._go(page, config.SITE_URL + "/showtimings")
            tabs = page.evaluate(JS_TABS)
            if config.DISCOVER_DAYS:
                tabs = tabs[: config.DISCOVER_DAYS]
            self.log(f"dates on screen: {[t[1] for t in tabs]}")
            for value, _label in tabs:                       # value is MM-DD-YYYY
                mm, dd, yy = value.split("-")
                date = f"{yy}-{mm}-{dd}"
                page.evaluate("v => document.querySelector('.ta-showDays[value=\"' + v + '\"] a').click()", value)
                page.wait_for_function("v => (document.querySelector('.ta-showDays.active') || {}).getAttribute('value') === v",
                                       arg=value, timeout=10000)
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:
                    pass
                page.wait_for_timeout(1200)
                res = parse_cards(page.evaluate(JS_CARDS), date)
                if not res["shows"]:                          # maybe still loading: wait once more
                    page.wait_for_timeout(3000)
                    res = parse_cards(page.evaluate(JS_CARDS), date)
                if not res["shows"]:
                    seen_text = page.evaluate("() => (document.querySelector('.ta-st-movie-wrapper') || document.body).innerText")
                    self.log(f"    page says: {' '.join(seen_text.split())[:150] or '(nothing)'}")
                for s in res["shows"]:
                    if s["show_id"] in seen:                 # same show under two dates = page had not switched yet
                        continue
                    seen.add(s["show_id"])
                    shows.append(s)
                movies.update(res["movies"])
                self.log(f"  {date}: {len(res['shows'])} shows")
        finally:
            page.close()
        return {"movies": movies, "shows": shows}

    def download(self, url, path):
        if url.startswith("/"):
            url = config.SITE_URL + url
        try:
            r = self.ctx.request.get(url, timeout=30000)
            if r.ok:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(r.body())
                return True
        except Exception:
            pass
        return False

    # ---------------------------------------------------------------- capture (logged-in seat map)
    def capture(self, show):
        """Open the show's seat map, read the seats, close it again right away."""
        url = f'{config.SITE_URL}/showdetail/{show["show_id"]}'
        for attempt in (1, 2):
            page = self.ctx.new_page()
            try:
                self._go(page, url)
                if "login" in page.url.lower():
                    page.close()
                    if attempt == 2:
                        raise LoginError("still redirected to login")
                    self.login()
                    continue
                page.locator(".ta-seatarrangment").first.wait_for(timeout=20000)
                page.wait_for_timeout(1500)
                info = parse_seatmap(page.evaluate(JS_SEATMAP))
            finally:
                if not page.is_closed():
                    page.close()
            if info["date"] and info["date"] != show["date"]:
                raise RuntimeError(f'seat map is for {info["date"]}, expected {show["date"]}')
            if info["time"] and info["time"] != show["time"]:
                raise RuntimeError(f'seat map is for {info["time"]}, expected {show["time"]}')
            return info
