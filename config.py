# ---- What to track ----------------------------------------------------------
CINEMA = "MidTown Cinemas, Pokhara"
SITE_URL = "https://midtown.com.np"
TZ = "Asia/Kathmandu"          # all showtimes are Nepal time, wherever this runs (PC)

# ---- Schedule ---------------------------------------------------------------
TRACKING_START_HOUR = 5   # begin daily tracking at 05:00 Nepal time
INTERVAL_MIN = 10         # capture each not-yet-started show of TODAY every N minutes
FUTURE_DAY_INTERVAL_MIN = 30   # shows on a LATER day are re-captured this often
# What happens to MidTown's seat map after a show starts is not known yet. We keep trying in the
# same fixed slots as the QFX tracker; a show that stops opening is dropped after 4 failures.
AFTER_START_WINDOW_MIN = 31
POST_START_SLOTS_MIN = [5, 5, 5, 5,  5,5]   # minutes AFTER the show starts
SLOT_LEAD_MIN = 0.5
LOOP_SLEEP_SEC = 15              # how often --loop checks what is due
DISCOVER_EVERY_MIN = 5           # refresh movie + showtime listings every N minutes
DISCOVER_DAYS = None             # None = every date MidTown shows on screen (no limit); or a number to cap it

# ---- Browser ----------------------------------------------------------------
HEADLESS = True           # invisible. Use `python worker.py --once --show` to watch it
VIEWPORT = {"width": 1600, "height": 1000}

# ---- Folders ----------------------------------------------------------------
DATA_DIR = "docs/data"
POSTER_DIR = "docs/posters"
AUTH_FILE = ".auth/state.json"   # saved login session (private, git-ignored)
