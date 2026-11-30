#!/usr/bin/env python3
"""
One-command helper to set live Amazon KDP purchase URLs / ISBNs across data/kdp_editions.json
and data/catalog.json once KDP review finishes.

Example:
  python3 scripts/set_kdp_links.py --flagship "https://www.amazon.com/dp/B0XXXXXXX" --vol1 "https://www.amazon.com/dp/B0YYYYYYY"
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KDP_JSON = ROOT / "data/kdp_editions.json"
CAT_JSON = ROOT / "data/catalog.json"


def main():
    ap = argparse.ArgumentParser(description="Attach live Amazon KDP URLs to print editions.")
    for eid in ("flagship", "vol1", "vol2", "vol3", "vol4"):
        ap.add_argument(f"--{eid}", help=f"Live Amazon URL for {eid}")
        ap.add_argument(f"--{eid}-isbn", help=f"Print ISBN for {eid}")
    args = ap.parse_args()
    kv = vars(args)

    kdp = json.loads(KDP_JSON.read_text(encoding="utf-8"))
    cat = json.loads(CAT_JSON.read_text(encoding="utf-8"))

    for item in kdp["editions"]:
        eid = item["id"]
        if kv.get(eid) is not None:
            item["amazonUrl"] = kv[eid].strip()
        if kv.get(f"{eid}_isbn") is not None:
            item["isbn"] = kv[f"{eid}_isbn"].strip()

    cat["meta"]["printEditions"] = kdp["editions"]
    KDP_JSON.write_text(json.dumps(kdp, indent=2, ensure_ascii=False), encoding="utf-8")
    CAT_JSON.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Updated Amazon KDP links in data/kdp_editions.json & data/catalog.json! Run `python3 scripts/publish_release.py` to publish.")


if __name__ == "__main__":
    main()
