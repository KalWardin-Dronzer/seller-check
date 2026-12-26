"""Shadow mode: run the agent beside the rules on every publisher whose verdict is known, and act on nothing.

Usage: python -m sellercheck.shadow data/snapshot.json data/shadow.json [limit]
"""
import json
import sys
import time

from .agent import MODEL, guard, investigate, suggestion
from .rules import Snapshot, check_publisher


def main(path, out, limit=None):
    snap = Snapshot(json.load(open(path, encoding="utf-8")))
    pubs = [s for s in snap.sellers if s["seller_type"] == "PUBLISHER"]
    known = [s for s in pubs if check_publisher(snap, s)["verdict"] != "not_checked"]
    unread = [s for s in pubs if check_publisher(snap, s)["verdict"] == "not_checked"]
    cases = known + unread[::len(unread) // 20 or 1][:20]  # plus 20 unread ones, spread over the list
    rows = []
    for s in cases[:int(limit)] if limit else cases:
        t = time.time()
        run = investigate(snap, s)
        rule, a = check_publisher(snap, s)["verdict"], run["answer"] or {}
        rows.append({"id": s["seller_id"], "domain": s["domain"], "rule": rule, "agent": a.get("verdict"),
                     "held": guard(snap, s, run), "note": a.get("note"), "suggestion": suggestion(snap, s, a.get("verdict")),
                     "seconds": round(time.time() - t, 1), "trace": run["trace"]})
        json.dump({"model": MODEL, "rows": rows}, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(len(rows), s["domain"], rule, a.get("verdict"), rows[-1]["held"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
