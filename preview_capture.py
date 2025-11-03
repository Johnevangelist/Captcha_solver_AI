import os, logging, requests, time
from config import Config

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s")
OUT = "demo_preview"
os.makedirs(OUT, exist_ok=True)

def wait_for_server(url, timeout=10, interval=0.5):
    """Wait until the server responds (simple GET) or timeout (seconds) expires."""
    start = time.time()
    while True:
        try:
            r = requests.get(url, timeout=2)
            if r.status_code < 500:
                return True
        except Exception:
            pass
        if time.time() - start > timeout:
            return False
        time.sleep(interval)

def save_login_html():
    ok = wait_for_server(Config.TARGET_URL, timeout=10)
    if not ok:
        raise RuntimeError(f"Server not reachable at {Config.TARGET_URL} after waiting")
    r = requests.get(Config.TARGET_URL, timeout=10)
    with open(os.path.join(OUT, "login.html"), "w", encoding="utf-8") as f:
        f.write(r.text)
    logging.info("Saved login.html")

def create_and_save_one(email_hint="preview@example.com"):
    r = requests.post(Config.API_CHECK, json={"email": email_hint}, timeout=10)
    r.raise_for_status()
    j = r.json()
    ch = j.get("challenge")
    if not ch:
        logging.info("No challenge created (maybe email considered registered). Try another hint.")
        return None
    cid = ch["id"]
    img_url = Config.DEMO_BASE + ch["image_url"]
    img = requests.get(img_url, timeout=10)
    fname = f"{ch['type']}_{cid}.png"
    with open(os.path.join(OUT, fname), "wb") as f:
        f.write(img.content)
    logging.info("Saved %s", fname)
    return cid

def main():
    logging.info("Starting preview capture...")
    ok = wait_for_server(Config.TARGET_URL, timeout=10)
    if not ok:
        logging.error("Demo server not up at %s — start demo_auth_server.py first", Config.TARGET_URL)
        return
    save_login_html()
    got = set()
    attempts = 0
    while len(got) < 2 and attempts < 12:
        hint = f"preview{attempts}@example.com"
        try:
            cid = create_and_save_one(hint)
            if cid:
                attempts += 1
            else:
                attempts += 1
        except Exception as e:
            logging.warning("Attempt %d failed: %s", attempts, e)
            attempts += 1
            time.sleep(0.4)
    logging.info("Preview capture done. Files in %s", OUT)
if __name__ == "__main__":
    main()
