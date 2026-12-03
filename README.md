# MidTown Cinemas box office tracker (Pokhara)

Separate project from the QFX tracker. Tracks MidTown Cinemas (midtown.com.np, MidTown Galleria, Newroad).

## How it works
1. **Discovery** (public page `/showtimings`): clicks every date tab MidTown shows (no limit) and reads each movie,
   its format (2D/3D), language, hall and showtimes.
2. **Capture** (logged-in seat map `/showdetail/<id>`): MidTown draws every seat as HTML with a status
   (Available / Reserved / Sold), so seats are simply counted - no image analysis.
3. **Revenue** = sold seats x the ticket price printed on that seat map (nothing is hardcoded).
   "Reserved" (orange) means someone is in checkout right now, so it is NOT counted as sold.
4. Everything is saved as JSON in `docs/data/` and shown on the local dashboard.

Revenue is an estimate from public seat maps, not an official MidTown figure.

## Setup (once)
1. `pip install -r requirements.txt` then `python -m playwright install chromium`
2. Copy `.env.example` to `.env` and fill in your own MidTown login (never share or commit `.env`).
3. Test discovery: `python worker.py --discover --show`
4. Test one cycle: `python worker.py --once --show`

## Run
`run_local.bat` (or `python serve.py --track`) starts the dashboard at http://localhost:9000 and the tracker together.

## Timings (edit `config.py`)
* Tracking starts at 05:00 Nepal time. Listings refresh every 5 min.
* Shows today are captured every 10 min until they start; shows on later days every 30 min.
* After a show starts it keeps trying at +2, +4, +6, +9 min; a show that stops opening is dropped after 4 failures.

## Notes
* The scraper only opens pages. It never clicks seats, Buy buttons or anything near payment, and it closes each
  seat map right after reading it (the site starts a 5-minute booking timer when a seat map is open).
* `probe.py` is the original diagnostic that saves pages and screenshots into `probe/`.
* Respect MidTown's Terms & Conditions. Keep the check interval reasonable.
