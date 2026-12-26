"""Compare an ad platform's sellers.json with its publishers' ads.txt files.

A snapshot is {"platform", "tag", "fetched_at", "sellers": [...], "files": [...]}.
Each file entry holds only the lines that name the platform, with line numbers.
A file that could not be read has "read": false. It is never counted as missing a line.
"""
from collections import defaultdict


def parse(text, platform):
    """Return the ads.txt records for one platform as [{n, id, rel, raw}]."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        body = raw.lstrip("\ufeff").split("#")[0].split(";")[0]
        part = [p.strip() for p in body.split(",")]
        if len(part) >= 3 and part[0].lower() == platform:
            out.append({"n": n, "id": part[1], "rel": part[2].upper(), "raw": raw.strip()})
    return out


class Snapshot:
    def __init__(self, data):
        self.platform, self.tag = data["platform"], data.get("tag", "")
        self.sellers = [{**s, "seller_id": str(s["seller_id"]),
                         "domain": s.get("domain", "").strip().lower(),
                         "seller_type": s["seller_type"].upper()} for s in data["sellers"]]
        self.by_id = defaultdict(list)
        for s in self.sellers:
            self.by_id[s["seller_id"]].append(s)
        self.files = defaultdict(dict)
        for f in data["files"]:
            self.files[f["domain"]][f["file"]] = f

    def lines(self, domain):
        """Platform lines on a domain, or None if neither file could be read."""
        got = [f for f in self.files.get(domain, {}).values() if f["read"]]
        if not got:
            return None
        return [{"file": f["file"], **l} for f in got for l in f["lines"]]


def check_publisher(snap, seller):
    """One verdict for a seller that should hold a DIRECT line on its own domain."""
    lines = snap.lines(seller["domain"])
    if lines is None:
        return {"verdict": "not_checked", "lines": []}
    ids = {s["seller_id"] for s in snap.sellers if s["domain"] == seller["domain"]}
    direct = [l for l in lines if l["rel"] == "DIRECT"]
    own = [l for l in direct if l["id"] == seller["seller_id"]]
    if own:
        return {"verdict": "ok", "lines": own}
    unlisted = [l for l in direct if l["id"] not in snap.by_id]
    if unlisted:
        return {"verdict": "unlisted_id", "lines": unlisted}
    other = [l for l in direct if l["id"] not in ids]
    if other:
        return {"verdict": "other_account", "lines": other}
    # A domain can have two seller IDs. If the other one is authorised, say so instead of "missing".
    if direct:
        return {"verdict": "second_id_only", "lines": direct}
    return {"verdict": "no_direct_line", "lines": lines}


def check_list(snap):
    """Problems in the seller list itself, and lines that contradict it."""
    found = []
    for i, group in snap.by_id.items():
        if len({s["domain"] for s in group}) > 1:
            found.append({"kind": "id_on_two_domains", "id": i, "domains": [s["domain"] for s in group]})
    unlisted, resold = defaultdict(set), defaultdict(set)
    for domain in snap.files:
        for l in snap.lines(domain) or []:
            group = snap.by_id.get(l["id"])
            if not group:
                unlisted[l["id"]].add(domain)
            elif l["rel"] == "RESELLER" and all(s["seller_type"] == "PUBLISHER" for s in group) \
                    and domain not in {s["domain"] for s in group}:
                resold[l["id"]].add(domain)
    for i, d in unlisted.items():
        found.append({"kind": "id_not_in_list", "id": i, "domains": sorted(d)})
    for i, d in resold.items():
        found.append({"kind": "publisher_account_resold", "id": i, "name": snap.by_id[i][0]["name"], "domains": sorted(d)})
    return sorted(found, key=lambda f: (f["kind"], -len(f["domains"]), f["id"]))


def direct_line(snap, seller_id):
    return f"{snap.platform}, {seller_id}, DIRECT" + (f", {snap.tag}" if snap.tag else "")
