"""Print the report. Usage: python -m sellercheck data/snapshot.json"""
import json
import sys
from collections import defaultdict

from .rules import Snapshot, check_list, check_publisher

SAY = {"ok": "authorises its own ID", "unlisted_id": "authorises an ID that is not in the list",
       "other_account": "authorises someone else's ID, not its own", "second_id_only": "authorises only its other ID",
       "no_direct_line": "has no DIRECT line", "not_checked": "could not be read, so not judged"}


def main(path):
    sys.stdout.reconfigure(encoding="utf-8")
    data = json.load(open(path, encoding="utf-8"))
    snap = Snapshot(data)
    groups = defaultdict(list)
    for s in snap.sellers:
        if s["seller_type"] == "PUBLISHER":
            r = check_publisher(snap, s)
            groups[r["verdict"]].append((s, r["lines"]))
    print(f"{snap.platform}, files read {data['fetched_at']}\n\nPublishers' own files")
    for v, text in SAY.items():
        print(f"  {len(groups[v]):4}  {text}")
    for v in ("unlisted_id", "other_account", "second_id_only", "no_direct_line"):
        print(f"\n{SAY[v].capitalize()}")
        for s, lines in groups[v]:
            seen = "; ".join(f"{l['file']} line {l['n']}: {l['id']} {l['rel']}" for l in lines[:3]) or "no line for this platform"
            print(f"  {s['seller_id']}  {s['domain']}  ({seen})")
    print("\nThe list itself")
    for f in check_list(snap):
        print(f"  {f['kind']}  {f['id']}  {f.get('name', '')}  {len(f['domains'])} domains: {', '.join(f['domains'][:5])}")


if __name__ == "__main__":
    main(sys.argv[1])
