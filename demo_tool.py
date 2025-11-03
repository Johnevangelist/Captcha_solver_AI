import os, time, logging, json, random
import requests
from config import Config
from captcha_solver import solve_from_url

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s")

DEBUG_DIR = Config.FILES.get("debug_dir", "debug_responses")
os.makedirs(DEBUG_DIR, exist_ok=True)
os.makedirs(os.path.dirname(Config.FILES["valid"]) or ".", exist_ok=True)

def load_emails(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def save_valid(email):
    with open(Config.FILES["valid"], "a", encoding="utf-8") as f:
        f.write(email + "\n")

class RateLimiter:
    def __init__(self, calls, period):
        from collections import deque
        self.calls = calls
        self.period = period
        self.queue = deque()

    def acquire(self):
        import time
        now = time.time()
        while self.queue and now - self.queue[0] >= self.period:
            self.queue.popleft()
        if len(self.queue) < self.calls:
            self.queue.append(now)
            return
        # need to wait
        wait = self.period - (now - self.queue[0])
        if wait < 0:
            wait = 0
        logging.info(f"Rate limit reached — sleeping {wait:.2f}s")
        time.sleep(wait + 0.1)
        self.acquire()

def run_one(email, session):
    logging.info(f"Checking {email}")
    try:
        r = session.post(Config.API_CHECK, json={"email": email}, timeout=15)
        r.raise_for_status()
        j = r.json()
        if j.get("registered"):
            logging.info(f"Registered (found) -> {email}")
            save_valid(email)
            return True
        challenge = j.get("challenge", {})
        cid = challenge.get("id")
        ctype = challenge.get("type")
        img_url = Config.DEMO_BASE + challenge.get("image_url")
        logging.info(f"Challenge {cid} type={ctype} img={img_url}")
        img_bytes = session.get(img_url, timeout=10).content
        with open(os.path.join(DEBUG_DIR, f"challenge_{cid}.png"), "wb") as f:
            f.write(img_bytes)
        if ctype == "grid":
            target = challenge.get("target")
            solved = solve_from_url(img_url, "grid", target=target)
            selected = solved.get("selected", [])
            logging.info(f"Solver selected: {selected}")
            v = session.post(Config.API_VERIFY, json={"id": cid, "selected": selected}, timeout=10)
        else:
            solved = solve_from_url(img_url, "puzzle")
            offset = int(solved.get("offset", 0))
            logging.info(f"Solver offset: {offset}")
            v = session.post(Config.API_VERIFY, json={"id": cid, "offset": offset}, timeout=10)
        v.raise_for_status()
        vr = v.json()
        if vr.get("ok"):
            logging.info(f"Challenge solved -> redirected to {vr.get('redirect')}. Email not registered (demo).")
            return False
        else:
            logging.info(f"Challenge solve failed -> {vr}")
            return False
    except Exception as e:
        logging.error(f"Error checking {email}: {e}")
        return False

def main():
    emails = load_emails(Config.FILES["emails"])
    if not emails:
        logging.error("No emails found in data/emails.txt (put one email per line).")
        return
    rate = Config.RATE_LIMIT
    rl = RateLimiter(rate["calls"], rate["period_seconds"])
    session = requests.Session()
    results = []
    for i, em in enumerate(emails, start=1):
        logging.info(f"[{i}/{len(emails)}] {em}")
        rl.acquire()
        ok = run_one(em, session)
        results.append((em, ok))
        # small jitter
        time.sleep(random.uniform(0.5, 1.4))
    valid = [e for e,ok in results if ok]
    logging.info("Done. Registered found: %d/%d", len(valid), len(emails))
    logging.info("Valid saved to %s", Config.FILES["valid"])

if __name__ == "__main__":
    main()
