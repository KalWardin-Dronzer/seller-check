"""Build a snapshot from the live files. Usage: python -m sellercheck.fetch iion.io data/snapshot.json"""
import concurrent.futures as cf
import datetime
import json
import ssl
import sys
import urllib.error
import urllib.request

from .rules import parse

UA = {"User-Agent": "Mozilla/5.0 (compatible; seller-check/0.1)", "Accept": "text/plain,*/*"}


def get(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.geturl(), r.read(8_000_000).decode("utf-8", "replace")


def is_page(text):
    head = text.lstrip("\ufeff \r\n\t")[:2000].lower()
    return head.startswith(("<!doctype", "<html", "<?xml", "<script", "<!--")) or "<html" in head


def fetch_file(domain, name, platform):
    """Say why a file could not be read. A blocked or failed request is not a missing file."""
    why = ""
    for base in (f"https://{domain}/", f"https://www.{domain}/", f"http://{domain}/"):
        try:
            url, text = get(base + name)
            if not is_page(text):
                return {"domain": domain, "file": name, "read": True, "url": url, "lines": parse(text, platform)}
            why = why or "web page instead of a text file"
        except urllib.error.HTTPError as e:
            why = why or f"HTTP {e.code}"
        except urllib.error.URLError as e:
            why = why or ("certificate not trusted" if isinstance(e.reason, ssl.SSLError) else "could not connect")
        except Exception as e:  # reset, timeout or bad response
            why = why or type(e).__name__
    return {"domain": domain, "file": name, "read": False, "why": why, "lines": []}


def main(platform, out):
    _, text = get(f"https://{platform}/sellers.json")
    listing = json.loads(text)
    tag = next((i["value"] for i in listing.get("identifiers", []) if "TAG" in i["name"].upper()), "")
    domains = sorted({s["domain"].strip().lower() for s in listing["sellers"] if s.get("domain")})
    with cf.ThreadPoolExecutor(16) as pool:
        files = list(pool.map(lambda j: fetch_file(*j, platform), [(d, f) for d in domains for f in ("ads.txt", "app-ads.txt")]))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"platform": platform, "tag": tag, "fetched_at": now, "sellers": listing["sellers"], "files": files}, fh, indent=1, ensure_ascii=False)
    print(f"{len(listing['sellers'])} sellers, {sum(f['read'] for f in files)} of {len(files)} files read")


if __name__ == "__main__":
    main(*sys.argv[1:3])
