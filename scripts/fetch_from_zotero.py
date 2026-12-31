#!/usr/bin/env python3
import json, os, time
from pathlib import Path
import requests

GROUP_ID = os.environ.get("ZOTERO_GROUP_ID", "6271906")

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "weisslabmit-lab-website/1.0 (+github actions)",
    "Accept": "application/json"
})

BASE = f"https://api.zotero.org/groups/{GROUP_ID}/items?format=csljson&limit=100"
TIMEOUT = 30
MAX_RETRIES = 5
MAX_PAGES = 50
GLOBAL_DEADLINE = time.time() + 12 * 60  # ~12 minutes max

def fetch(url):
    attempt = 0
    while True:
        if time.time() > GLOBAL_DEADLINE:
            raise TimeoutError("Global deadline reached while fetching Zotero API")
        try:
            r = SESSION.get(url, timeout=TIMEOUT)
        except requests.RequestException:
            attempt += 1
            if attempt > MAX_RETRIES:
                raise
            time.sleep(1.5 * attempt)
            continue

        backoff = r.headers.get("Backoff") or r.headers.get("Retry-After")
        if backoff:
            try:
                delay = float(backoff)
            except ValueError:
                delay = 5.0
            print(f"Zotero throttling; sleeping {delay:.1f}s …", flush=True)
            time.sleep(delay)

        if 200 <= r.status_code < 300:
            return r
        elif r.status_code in (429, 503):
            attempt += 1
            if attempt > MAX_RETRIES:
                r.raise_for_status()
            sleep_for = 3.0 * attempt
            print(f"HTTP {r.status_code}; retrying in {sleep_for:.1f}s …", flush=True)
            time.sleep(sleep_for)
            continue
        else:
            r.raise_for_status()

def fetch_library():
    """Read one consistent Zotero snapshot, or fail before touching site data."""
    url = BASE
    items = []
    ids = set()
    expected = version = None
    for page in range(1, MAX_PAGES + 1):
        print(f"Fetching page {page}", flush=True)
        response = fetch(url)
        total = response.headers.get("Total-Results")
        revision = response.headers.get("Last-Modified-Version")
        if page == 1:
            expected, version = total, revision
        elif total != expected or revision != version:
            raise ValueError("Zotero changed during pagination. Run sync again.")

        batch = response.json()
        if isinstance(batch, dict):
            batch = batch.get("items")
        if not isinstance(batch, list) or not batch:
            raise ValueError(f"Empty or invalid Zotero page {page}")
        for item in batch:
            if not isinstance(item, dict) or not item.get("id") or not item.get("type"):
                raise ValueError(f"Invalid Zotero item on page {page}")
            if item["id"] in ids:
                raise ValueError("Repeated Zotero ID during pagination")
            ids.add(item["id"])
        items.extend(batch)
        url = response.links.get("next", {}).get("url")
        if not url:
            if expected is not None and len(items) != int(expected):
                raise ValueError(f"Expected {expected} items, received {len(items)}")
            return items
        time.sleep(0.2)
    raise ValueError(f"Exceeded {MAX_PAGES} pages. Discarding partial response.")


def main():
    items = fetch_library()
    target = Path("data/publications.zotero.json")
    target.parent.mkdir(exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(target)
    print(f"Saved {len(items)} items to {target}", flush=True)


if __name__ == "__main__":
    main()
