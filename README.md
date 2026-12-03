🎬 MidTown Box Office Tracker

A Python tool that estimates how well movies are selling at MidTown Cinemas, Pokhara by watching the public seat maps and counting sold seats over time. Results show up on a small dashboard that runs on your own computer.

Dashboard

Unofficial project. It is not affiliated with MidTown Cinemas. All revenue figures are estimates based on publicly visible seat maps, not official box office numbers.

What it does
Finds every movie, showtime, hall and format (2D / 3D) for every date shown on the website, with no day limit.
Opens each show's seat map on a schedule and counts sold, reserved and available seats.
Estimates revenue as sold seats × ticket price, using the price printed on the seat map (nothing is hardcoded).
Keeps the full history of each show, so you can see how sales build up before it starts.
Shows everything on a local dashboard with posters, per-show and per-movie totals.
How it works
Discovery. A headless browser (Playwright) reads the public showtimings page and clicks through each date.
Capture. For each show it opens the seat map and reads the seat status straight from the page. No image analysis is needed.
Estimate. Sold seats are multiplied by the ticket price on that seat map. "Reserved" seats (someone is in checkout) are not counted as sold.
Store and display. Results are saved as JSON files in docs/data/ and shown by a small local web server.
Quick start

You need Python 3.10+ and a free MidTown account (the seat maps need a login).

bash
pip install -r requirements.txt
python -m playwright install chromium
Copy .env.example to .env and fill in your own MidTown login:
MIDTOWN_EMAIL=you@example.com
MIDTOWN_PASSWORD=yourpassword

.env is git-ignored. Never commit or share it. 2. Test it: python worker.py --discover --show 3. Run the tracker and dashboard together: python serve.py --track --port 9000 (or run_local.bat on Windows) 4. Open http://localhost:9000

Settings

Everything is in config.py:

Setting	What it does
INTERVAL_MIN	How often today's upcoming shows are captured
FUTURE_DAY_INTERVAL_MIN	How often shows on later days are captured
POST_START_SLOTS_MIN	When to capture after a show has started
DISCOVER_DAYS	None for every date on screen, or a number to limit it
Project layout
worker.py     schedules discovery and captures
scraper.py    browser automation (Playwright)
analyze.py    seat counts and revenue estimate
datastore.py  saves show history as JSON
serve.py      local web server for the dashboard
docs/         dashboard page, posters and data
probe.py      diagnostic tool that saves pages for debugging
Good to know
The scraper only opens pages. It never selects seats or goes near booking or payment, and it closes each seat map right after reading it.
Only seat status counts are stored. No customer information is read or saved.
Your login stays on your computer and is only used to open seat maps.
Please be considerate: keep the check intervals reasonable and respect MidTown's Terms & Conditions.
If MidTown changes its website, the scraper may need updating.
Built with

Python · Playwright · plain HTML/JavaScript dashboard

Disclaimer

For personal and educational use. Numbers are estimates and may be wrong. Use at your own risk.
