"""The text of the PDFs that the records point to, for the GitHub mode (no hub). Runs on GitHub runners, not on the box.

For each session file DATA/<house>/<asm>-<sess>.jsonl it writes DATA/text/<house>/<asm>-<sess>/<sitting>.jsonl (a file for
each sitting keeps each file far under GitHub's 100 MB limit): one line per PDF,
{"id": <url>, "kind", "record", "bytes", "sha256", "pages", "pages_text", "pages_ocr", "pages_not_read", "method", "text"},
sorted by id. method: "text" (the PDF's own text), "ocr" (tesseract), "text+ocr", "none" (no text), or "missing" (the site
gave no PDF; "status" says why). Pages are separated by a form feed (\\f).

A page goes to OCR when its own text has less than 200 letters (a scan, or a font without Unicode under a running header),
or when it is not real text: Latin letters that are not English (old Indian fonts such as Kruti Dev give Latin letters),
or Indian-script text in the order of drawing (vowel signs before their consonant: 'িবচািৰ', drawing_order true). U+FFFD and
doubled vowel signs of a broken font map are removed first. "v" is the version of these rules.
OCR reads at most OCR_PAGES pages of one PDF; pages_not_read counts the others (their text is empty if it is not real).
With --pdfs DIR the PDFs go to zip files DIR/<house>/<asm>-<sess>.<n>.zip (not more than 1.5 GB each) for the release step.

At most MAX_CHARS characters of text for one PDF ("text_cut" gives the full length). Links to neva.gov.in (puddu), which
answers only from India, are read from cms.neva.gov.in. A session is read again only for the PDFs that its text files do not
have, or that were missing. Stops at NEVA_MAX_HOURS (default 5).
Needs poppler-utils and tesseract-ocr with the language packs. Run: python pdf_text.py DATA house [--part I/N] [--pdfs DIR]
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

import crawl

V = 2                    # the version of the rules: a run reads a PDF again when its line has an older "v"
OCR_PAGES = 100
MAX_CHARS = 300_000
ZIP_MAX = 1.5e9
LANG = {**dict.fromkeys("hpvs raj mpla bla blc uplc upvs hrla jhla chg utkh dla".split(), "hin"), "mhla": "mar", "mhlc": "mar",
        "goa": "mar", "gujarat": "guj", "pvs": "pan", "odisha": "ori", "tripura": "ben", "wbla": "ben", "asla": "asm",
        "tnla": "tam", "puddu": "tam", **dict.fromkeys("apa apc tsla tslc".split(), "tel"), "kla": "kan", "klc": "kan",
        "kerala": "mal", "sikkim": "nep", "jkla": "urd"}           # the other houses write English
EN = set("the of and to in is for by on with as be has have are was were which from at this that or an not it will under "
         "any no such state government department district scheme year years per during whether if what said details amount "
         "been also all their there these other may shall into crore lakh rs total".split())


INDIC = "\u0900-\u0dff\u0600-\u06ff"                                     # Devanagari to Malayalam; Urdu
PREBASE = "\u093f\u09bf\u09c7\u09c8\u0a3f\u0abf\u0b47\u0b48\u0bc6\u0bc7\u0bc8\u0d46\u0d47\u0d48"  # vowel signs drawn before the consonant
ORPHAN = re.compile(rf"(?:^|[^\u0900-\u0dff\u200c\u200d])[{PREBASE}]", re.M)


def letters(s):
    return sum(c.isalpha() for c in s)


def indic(s):
    return len(re.findall(f"[{INDIC}]", s))


def fix(page):
    """Removes U+FFFD and doubled vowel signs that a broken font map gives ('பே�ரவைைத்' -> 'பேரவைத்')."""
    return re.sub(r"([\u0900-\u0dff])\1+", lambda m: m.group(1) if unicodedata.category(m.group(1))[0] == "M" else m.group(0),
                  page.replace("\ufffd", ""))


def drawing_order(text):
    """True when vowel signs come before their consonant (the order of drawing, not of Unicode): then they start words."""
    n = len(ORPHAN.findall(text))
    return n >= 3 and n > 0.002 * indic(text)


def real_text(page):
    """True when a page's own text is text: Indian-script letters, or English words."""
    n = letters(page)
    if n < 40:
        return False
    if indic(page) > 0.3 * n:
        return True
    if sum(1 for c in page if "\u00c0" <= c <= "\u024f") > 0.05 * n:      # old Indian fonts mapped to Latin-1 letters ('ªõOf´')
        return False
    words = re.findall(r"[^\W\d_]+", page.lower())
    return sum(w in EN for w in words) > 0.15 * len(words)


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, timeout=600).stdout


def ocr(pdf, page, lang):
    with tempfile.TemporaryDirectory() as d:
        run("pdftoppm", "-f", str(page), "-l", str(page), "-r", "200", "-gray", "-png", pdf, f"{d}/p")
        png = next(Path(d).glob("p*.png"), None)
        return run("tesseract", str(png), "stdout", "-l", lang).decode("utf-8", "replace") if png else ""


def read_pdf(path, lang, pool):
    """(fields, text) of one PDF file."""
    m = re.search(rb"Pages:\s+(\d+)", run("pdfinfo", path))
    text = run("pdftotext", "-layout", "-enc", "UTF-8", path, "-").decode("utf-8", "replace")
    pages = [fix(p) for p in text.split("\f")[:int(m.group(1)) if m else None]]
    drawn = drawing_order(text)
    # OCR for a page with less than 200 letters (a scan with a running header), with text that is not real text, or with
    # Indian-script text in the order of drawing
    bad = [i for i, p in enumerate(pages) if letters(p) < 200 or not real_text(p) or (drawn and indic(p) > 50)]
    todo, n_ocr = bad[:OCR_PAGES], 0
    for i, t in zip(todo, pool.map(lambda i: ocr(path, i + 1, lang), todo)):
        if drawn and t.strip() or not real_text(pages[i]) or letters(t) > letters(pages[i]):
            pages[i], n_ocr = t, n_ocr + 1
    for i in bad[OCR_PAGES:]:
        pages[i] = pages[i] if real_text(pages[i]) else ""          # no Kruti Dev letters in the text
    n_text = len(pages) - n_ocr - len(bad[OCR_PAGES:])
    method = "+".join(x for x, n in (("text", n_text), ("ocr", n_ocr)) if n) or "none"
    return {"pages": len(pages), "pages_text": n_text, "pages_ocr": n_ocr, "pages_not_read": len(bad[OCR_PAGES:]),
            "method": method, "drawing_order": drawn}, "\f".join(p.strip() for p in pages)


class Zips:
    """The PDFs of one session into DIR/<asm>-<sess>.<n>.zip files of not more than ZIP_MAX bytes."""
    def __init__(self, folder, stem):
        self.folder, self.stem, self.z, self.size = folder, stem, None, 0

    def add(self, name, body):
        if self.z is None or self.size + len(body) > ZIP_MAX:
            self.close()
            self.folder.mkdir(parents=True, exist_ok=True)
            n = len(list(self.folder.glob(f"{self.stem}.*.zip")))
            self.z, self.size = zipfile.ZipFile(self.folder / f"{self.stem}.{n}.zip", "w", zipfile.ZIP_STORED), 0
        self.z.writestr(name, body)
        self.size += len(body)

    def close(self):
        if self.z:
            self.z.close()
            self.z = None


def session(s, pool, house, f, out, pdfs, deadline, kinds):
    """Reads the PDFs of one session file that the folder `out` does not have yet. Returns the count of refused requests in a row."""
    rows = [(d["id"], d) for d in map(json.loads, f.open(encoding="utf-8"))]
    have = {d["id"]: d for g in sorted(out.glob("*.jsonl")) for d in map(json.loads, g.open(encoding="utf-8"))}
    todo = [x for x in crawl.pdf_links(rows) if x[1] in kinds and (have.get(x[0], {}).get("method", "missing") == "missing" or have[x[0]].get("v", 1) < V)]
    if not todo:
        return 0
    zips, refused, lang = Zips(pdfs / house, f.stem) if pdfs else None, 0, "+".join(dict.fromkeys([LANG.get(house, "eng"), "eng"]))
    try:
        for url, kind, rid in todo:
            if time.time() > deadline or refused >= 5:
                break
            try:
                r = s.get(url.replace("://neva.gov.in/", "://cms.neva.gov.in/", 1), timeout=120, headers={"User-Agent": crawl.UA})
            except requests.RequestException as e:
                r, err = None, type(e).__name__
            time.sleep(2)
            rec, new = {"id": url, "kind": kind, "record": rid, "v": V}, have.get(url, {}).get("method", "missing") == "missing"
            if r is None or r.status_code in (403, 429, 503):
                refused += 1
                print(f"{url}: {'no answer, ' + err if r is None else r.status_code}", flush=True)
                continue
            refused = 0
            if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                have[url] = {**rec, "method": "missing", "status": r.status_code, "bytes": len(r.content), "text": ""}
                continue
            with tempfile.NamedTemporaryFile(suffix=".pdf") as t:
                t.write(r.content)
                t.flush()
                fields, text = read_pdf(t.name, lang, pool)
            have[url] = {**rec, "bytes": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest(), **fields,
                         "text": text[:MAX_CHARS], **({"text_cut": len(text)} if len(text) > MAX_CHARS else {})}
            if zips and new:                                                 # a PDF read again for new rules is in a zip already
                zips.add(crawl.bucket_path(url), r.content)
    finally:
        if zips:
            zips.close()
        by = defaultdict(list)
        for k in sorted(have):
            by[have[k]["record"].split("/")[3]].append(have[k])          # record id: house/asm/sess/sitting/...
        out.mkdir(parents=True, exist_ok=True)
        for sitting, recs in by.items():
            g = out / f"{sitting}.jsonl"
            g.with_suffix(".tmp").write_text("".join(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n" for d in recs), encoding="utf-8")
            g.with_suffix(".tmp").replace(g)
        print(f"{house} {f.stem}: {len(have)} PDFs in {len(by)} text files", flush=True)
    return refused


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("house")
    ap.add_argument("--part", default="0/1", help="I/N: only the sessions at place I modulo N (one house in N jobs)")
    ap.add_argument("--pdfs", type=Path, help="put the PDFs in zip files in this folder")
    ap.add_argument("--kinds", default="question,debate", help="record kinds whose PDFs to read (business,paper: long reports)")
    a = ap.parse_args()
    part, parts = map(int, a.part.split("/"))
    deadline = time.time() + float(os.environ.get("NEVA_MAX_HOURS", "5")) * 3600
    data, s = Path(a.data), requests.Session()
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        files = sorted((data / a.house).glob("*.jsonl"), key=lambda f: [-int(x) for x in f.stem.split("-")])   # newest first
        for k, f in enumerate(files):
            if k % parts != part:
                continue
            if time.time() > deadline:
                print("stop: time limit", flush=True)
                return 0
            if session(s, pool, a.house, f, data / "text" / a.house / f.stem, a.pdfs, deadline, a.kinds.split(",")) >= 5:
                print("stop: the site refused 5 requests in a row", flush=True)
                return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
