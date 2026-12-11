"""Lists the sessions of every NeVA house into houses.json: {house: {"title", "sessions": [[assembly, session, name], ...]}},
newest first.

The setup workflow runs it before setup_family.py, so new sessions get queue items. A house that does not answer keeps its
entry from the committed houses.json. About 300 requests in all, one at a time with a 1 s pause.
Run: python discover.py [house ...]
"""
import html
import json
import re
import sys
import time
from pathlib import Path

import requests

from crawl import LANG_EN, UA, base, clean

OUT = Path(__file__).parent / "houses.json"
# the house sites linked from https://neva.gov.in/Home/NeVA (2026-12-11), plus jhla and jkla (Jharkhand, J&K: read by civic-officials)
HOUSES = ("apa apc arla asla bla blc chg dla goa gujarat hla hpvs hrla jhla jkla kerala kla klc manipur mgla mhla mhlc mizo mpla "
          "nagaland odisha puddu pvs raj sikkim tnla tripura tsla tslc uplc upvs utkh wbla").split()
DEMO = re.compile(r"demo|प्रदर्शन|youth|डेमो|డెమో", re.I)      # practice sessions the sites list next to the real ones


def get(s, url, **params):
    time.sleep(1)
    r = s.get(url, params=params, timeout=60, headers={"User-Agent": UA})
    r.raise_for_status()
    r.encoding = "utf-8"
    return r


def options(page, select_id):
    """[(value, text)] of a <select>, without the 'Select' entry."""
    m = re.search(r'id="' + select_id + r'"[\s\S]*?</select>', page)
    return [(int(v), clean(html.unescape(x))) for v, x in re.findall(r'<option[^>]*value="(\d+)"[^>]*>([^<]*)', m.group(0))
            if v != "0"] if m else []


def order(sessions):
    """Newest first: by assembly id, then session code; ids like 1957 (Himachal's old territorial councils) last. The site's
    default session list is not a better guide: it points to an older assembly in Chhattisgarh (checked 2026-12-11).
    A session that the site lists twice under two names (Assam 14-2) is kept once: the site gives it the same data."""
    once = {}
    for x in sessions:
        once.setdefault((x[0], x[1]), x)
    return sorted(once.values(), key=lambda x: (x[0] >= 1000, -x[0], -x[1]))


def house(h):
    s = requests.Session()
    home = get(s, base(h) + "/").text
    get(s, base(h) + "/Home/ChangeInEngCulture", lang=LANG_EN, langCulCode="en-US")
    title = clean(html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<title>([\s\S]*?)</title>", home) or [None, ""])[1])))
    frag = get(s, base(h) + "/Questions/FetchDataList", LstItem=0, Type=0).text
    sessions = []
    for a, _ in options(frag, "assemblyLst"):
        try:
            rows = get(s, base(h) + "/Questions/SessionList", AssemblyId=a).json()
        except ValueError:                      # an assembly without sessions answers with an HTML error page
            continue
        sessions += [[a, x["SessionCode"], clean(x["SessionName"])] for x in rows
                     if x.get("SessionCode") and not DEMO.search(x.get("SessionName") or "")]
    return {"title": title, "sessions": order(sessions)}


def main(hosts):
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    for h in hosts:
        try:
            old[h] = house(h)
            print(h, len(old[h]["sessions"]), "sessions", flush=True)
        except (requests.RequestException, ValueError) as e:
            print(h, "kept the old entry:", type(e).__name__, str(e)[:100], flush=True)
    OUT.write_text(json.dumps(dict(sorted(old.items())), ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:] or HOUSES)
