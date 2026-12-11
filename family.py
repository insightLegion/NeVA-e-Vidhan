"""What this family scrapes: one project per NeVA house site (<house>.neva.gov.in), one queue item per session.

houses.json (written by discover.py) lists the sessions. The newest session of each house gets the ISO week in its key, so the
weekly setup run collects it again (new sittings, answers laid later). Older sessions are collected once.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
FAMILY = json.loads((HERE / "scrape.json").read_text())["family"]
HOUSES = json.loads((HERE / "houses.json").read_text()) if (HERE / "houses.json").exists() else {}
WEEK = "{}w{:02d}".format(*date.today().isocalendar()[:2])


def name(title):
    """'Welcome to Bihar Council Legislative session and proceedings | National eVidhan Application' -> 'Bihar Council'."""
    return re.sub(r"^Welcome to |\s*Legislative session and proceedings.*$", "", html.unescape(title)).strip()


def items(house, sessions):
    out = []
    for k, (asm, sess, sname) in enumerate(sessions):         # sessions: newest first (discover.py sorts them)
        key = f"{asm}-{sess}" + (f"@{WEEK}" if k == 0 else "")
        out.append({"key": key, "payload": {"house": house, "asm": asm, "sess": sess, "name": sname}})
    return out


PROJECTS = [
    {
        "name": f"{FAMILY}-{h}",
        "title": f"NeVA: {name(v['title'])} ({h}.neva.gov.in)",
        "task": "crawl",
        "target": f"{h}.neva.gov.in",
        "env": {},
        "probe": f"{FAMILY}:{h}.neva.gov.in",
        "unit_label": "session", "record_label": "question, business item, paper, debate or sitting",
        "items": items(h, v["sessions"]),
    }
    for h, v in HOUSES.items() if v["sessions"]
]

PROBES = [{"name": p["probe"], "url": f"https://{p['target']}/", "expect": "eVidhan"} for p in PROJECTS]
