"""The crawl without the hub: the records of each session go to OUT/<house>/<asm>-<sess>.jsonl, one record per line
({"id": <record id>, ...data}), sorted by id. The record ids and fields are the ones the `crawl` task gives the hub.

Use: until the family is on scrape.s1d.me, the scrape workflow of the private repo insightLegion/neva-data runs this and
commits the files there (trideep, 2026-12-11). Keep that repo under ~1 GB. No PDFs: one sitting can have 100+ MB of PDFs.
Git packs these files about 6 times smaller (pilot: 11.5 MB of files = 1.9 MB packed), so the cap is on the files: 4,500 MB.

A session file that exists is not read again, except the newest session of each house (new sittings and answers come there).
An empty file = a session without sittings. Stops at NEVA_MAX_HOURS (default 5) or when OUT passes NEVA_MAX_MB (default 4500).

Run: python to_files.py OUT [house ...] [--sessions N] [--part I/N]     (exit code 1 when a session failed; the files that are done stay)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests
from scrape_hub_client import LocalHub

import crawl
from family import HOUSES


def size_mb(out):
    return sum(f.stat().st_size for f in Path(out).rglob("*.jsonl")) / 1e6


def jsonl(rows):
    return "".join(json.dumps({"id": rid, **d}, ensure_ascii=False, sort_keys=True) + "\n" for rid, d in sorted(rows, key=lambda r: r[0]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("houses", nargs="*")
    ap.add_argument("--sessions", type=int, default=0, help="at most N sessions per house, newest first (0 = all)")
    ap.add_argument("--part", default="0/1", help="I/N: only the sessions at place I modulo N (one long house in N jobs)")
    a = ap.parse_args()
    part, parts = map(int, a.part.split("/"))
    deadline = time.time() + float(os.environ.get("NEVA_MAX_HOURS", "5")) * 3600
    max_mb = float(os.environ.get("NEVA_MAX_MB", "4500"))
    hub, failed = LocalHub(), 0
    for h in a.houses or list(HOUSES):
        sessions = HOUSES.get(h, {}).get("sessions", [])
        for k, (asm, sess, name, *_) in enumerate(sessions[:a.sessions] if a.sessions else sessions):
            f = Path(a.out) / h / f"{asm}-{sess}.jsonl"
            if k % parts != part or (f.exists() and k > 0):
                continue
            if time.time() > deadline or size_mb(a.out) > max_mb:
                print(f"stop: {'time' if time.time() > deadline else 'size'} limit", flush=True)
                return 1 if failed else 0
            try:
                rows = crawl.session_records(hub, requests.Session(), {"house": h, "asm": asm, "sess": sess, "name": name})
            except (crawl.Unreachable, ValueError) as e:      # ValueError: the dates call did not return JSON
                print(f"{h} {asm}-{sess} failed: {e}", flush=True)
                failed += 1
                continue
            f.parent.mkdir(parents=True, exist_ok=True)
            f.with_suffix(".tmp").write_text(jsonl(rows), encoding="utf-8")
            f.with_suffix(".tmp").replace(f)                   # a cut run leaves no half file
            print(f"{h} {asm}-{sess}: {len(rows)} records", flush=True)
    print(f"counters {hub.counts}, {failed} sessions failed, {size_mb(a.out):.1f} MB in {a.out}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
