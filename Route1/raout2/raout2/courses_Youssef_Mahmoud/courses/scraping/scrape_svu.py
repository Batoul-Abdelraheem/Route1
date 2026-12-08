"""Scraper for South Valley University (svu.edu.eg) - the governmental one.

Starts from the regulations pages of the general administration for
student affairs, follows links about regulations / courses / programs
and downloads every PDF it finds into data/raw_svu/.
If the run stops, run it again and it continues where it stopped.
Usage:  python scrape_svu.py [--max-pages 300]
"""

import argparse
import hashlib
import json
import os
import re
import time
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

SITE = "svu"
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "raw_" + SITE)

START_URLS = [
    "https://www.svu.edu.eg/ar/gasa/%D9%84%D9%88%D8%A7%D8%A6%D8%AD-%D8%A7%D9%84%D9%83%D9%84%D9%8A%D8%A7%D8%AA/",   # لوائح الكليات
    "https://www.svu.edu.eg/ar/gasa/%d8%a7%d9%84%d9%84%d9%88%d8%a7%d8%a6%d8%ad/",   # اللوائح
    "https://www.svu.edu.eg/ar/gasa/%d9%83%d8%aa%d8%a8-%d9%88%d8%a3%d8%af%d9%84%d8%a9/",   # كتب وأدلة
]

# keep the crawl on the main site only (svnu.svu.edu.eg belongs to another university)
ALLOWED_HOSTS = ["www.svu.edu.eg", "svu.edu.eg"]

KEYWORDS = ["لوائح", "لائحة", "اللوائح", "مقرر", "مقررات", "برنامج", "برامج",
            "دليل", "regulation", "course", "program", "syllabus", "pdf"]

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                         "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
           "Accept-Language": "ar,en;q=0.8"}

DELAY = 1.0          # seconds between requests
TIMEOUT = 30         # seconds per request
RETRIES = 2          # extra tries after the first one
MAX_MB = 80          # skip files bigger than this


def same_site(url):
    return urlparse(url).netloc in ALLOWED_HOSTS


def norm(url):
    """Key used to open the same page once (www, %-encoding and # do not matter)."""
    parts = urlparse(url)
    return parts.netloc.lower().replace("www.", "") + unquote(parts.path).lower().rstrip("/")


def is_interesting(url, text):
    low = unquote(url).lower()
    if low.endswith(".pdf"):
        return True
    for word in KEYWORDS:
        if word in unquote(url) or word in text:
            return True
    return False


def clean_name(url, number, ext):
    """Make a short safe file name from the url."""
    last = unquote(urlparse(url).path.rstrip("/").split("/")[-1])
    last = re.sub(r"[^\w\u0600-\u06FF.\-]+", "_", last).strip("_")
    if not last.lower().endswith(ext):
        last = last + ext
    return "%03d_%s" % (number, last[-70:])


def get(session, url):
    """GET with retries. Returns a response or None."""
    for attempt in range(RETRIES + 1):
        try:
            return session.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        except requests.RequestException as e:
            print("   failed: %s (try %d)" % (e, attempt + 1))
            time.sleep(2)
    return None


def write_manifest(manifest):
    with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def save(data, url, title, manifest):
    """Write one file and add its record to the manifest."""
    ext = ".pdf" if url.lower().endswith(".pdf") else ".html"
    name = clean_name(url, len(manifest) + 1, ext)
    if not title:                                  # fallback when the link text is unknown
        title = unquote(urlparse(url).path.split("/")[-1])
    with open(os.path.join(OUT_DIR, name), "wb") as f:
        f.write(data)
    manifest.append({"url": url,
                     "path": "data/raw_%s/%s" % (SITE, name),
                     "title": title,
                     "bytes": len(data),
                     "sha256": hashlib.sha256(data).hexdigest()})
    write_manifest(manifest)


def main():
    parser = argparse.ArgumentParser(description="scrape svu.edu.eg regulations and pdf files")
    parser.add_argument("--max-pages", type=int, default=200, help="maximum urls to open")
    parser.add_argument("--max-mb", type=int, default=MAX_MB, help="skip files bigger than this")
    args = parser.parse_args()
    max_bytes = args.max_mb * 1024 * 1024

    os.makedirs(OUT_DIR, exist_ok=True)
    session = requests.Session()
    queue = list(START_URLS)
    seen = set()
    titles = {}          # url -> link text, used as a fallback title
    manifest = []
    done = set()
    if os.path.exists(os.path.join(OUT_DIR, "manifest.json")):      # continue an old run
        manifest = json.load(open(os.path.join(OUT_DIR, "manifest.json"), encoding="utf-8"))
        done = {norm(m["url"]) for m in manifest}
    queue_file = os.path.join(OUT_DIR, "queue.json")
    if os.path.exists(queue_file):
        queue = json.load(open(queue_file, encoding="utf-8"))
    errors = []
    skipped = 0

    while queue and len(seen) < args.max_pages:
        url = queue.pop(0)
        key = norm(url)
        if key in seen or key in done or not same_site(url):
            continue
        seen.add(key)
        print("[%d] %s" % (len(seen), url))

        r = get(session, url)
        if r is None or r.status_code != 200:
            errors.append((url, "request failed" if r is None else "status %d" % r.status_code))
            continue

        ctype = r.headers.get("content-type", "").lower()
        if len(r.content) > max_bytes:
            print("   too big, skipped"); skipped += 1
            continue

        if "pdf" in ctype or url.lower().endswith(".pdf"):
            save(r.content, url, titles.get(url, ""), manifest)
        elif "html" in ctype:
            soup = BeautifulSoup(r.content, "html.parser")
            title = soup.title.get_text(strip=True) if soup.title else titles.get(url, "")
            save(r.content, url, title, manifest)
            # look for more links to follow
            for a in soup.find_all("a", href=True):
                link = urljoin(url, a["href"].strip()).split("#")[0]
                text = a.get_text(" ", strip=True)
                if norm(link) in seen or link in queue or not same_site(link):
                    continue
                if is_interesting(link, text):
                    titles.setdefault(link, text)
                    queue.append(link)
        else:
            print("   not html/pdf (%s), skipped" % ctype); skipped += 1

        with open(queue_file, "w", encoding="utf-8") as f:
            json.dump(queue, f, ensure_ascii=False)
        time.sleep(DELAY)

    write_manifest(manifest)
    pdfs = len([m for m in manifest if m["path"].endswith(".pdf")])
    print("\nDone. urls opened: %d" % len(seen))
    print("files saved: %d (pdf %d, html %d)" % (len(manifest), pdfs, len(manifest) - pdfs))
    print("failed      : %d" % len(errors))
    for url, why in errors[:8]: print("   %s -> %s" % (url, why))
    print("skipped     : %d" % skipped)


if __name__ == "__main__":
    main()
