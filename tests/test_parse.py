"""Parsing tests on saved NeVA fragments (no network). Pages: Himachal (hpvs) assembly 14 session 13, Bihar (bla) 18/4."""
import json
from pathlib import Path

import crawl

PAGES = Path(__file__).parent / "pages"


def page(name):
    return (PAGES / name).read_text(encoding="utf-8")


def test_dates_in_english_give_iso_dates():
    ds = crawl.parse_dates(json.loads(page("hp-dates.json")))
    assert ds[0] == (2247, "21/Nov/2026") and len(ds) == 6
    assert crawl.iso("21/Nov/2026") == "2026-11-21" and crawl.iso("21 नवम्बर, 2026") is None


def test_hp_questions_all_types():
    qs = crawl.parse_questions(page("hp-questions.html"))
    assert len(qs) == 72
    assert {crawl.qtype_code(q["question_type"]) for q in qs} == {"S", "U"}
    q = qs[0]
    assert q["question_no"].isdigit() and q["subject"] and "Q.No" not in q["subject"]
    assert q["question"].startswith("(क)") and "\n" in q["question"]
    assert q["answer_pdf"].startswith("https://cms.neva.gov.in/NeVA/HPVS/FileStructures//PaperLaid/14/13/")
    assert q["member"] and q["ministry"] and q["department"]


def test_bihar_member_carries_the_seat_number():
    qs = crawl.parse_questions(page("bla-questions.html"))
    assert len(qs) == 12
    q = qs[0]
    assert (q["question_no"], q["member"], q["member_ac_no"]) == ("473", "SANGITA DEVI", 65)
    assert q["subject"] == "सड़क का चौड़ीकरण" and q["question_type"] == "Starred Questions"
    assert q["answer_pdf"].endswith("18_4_S_12120_V1_signed.pdf") and q["answer_regional_pdf"] is None


def test_business_and_papers():
    lob = crawl.parse_items(page("hp-business.html"))
    assert lob[0]["row"] == "1" and lob[0]["pdfs"] == []
    assert any(x["pdfs"] for x in lob)
    papers = crawl.parse_items(page("hp-papers.html"))
    assert papers[0]["row"] == "4.1.1" and papers[0]["pdfs"][0].endswith("/AssemblyFiles/14/13/20261120/Documents/L4_1_1.pdf")
    assert "विद्युत अधिनियम" in papers[0]["text"]
    assert len({p["row"] for p in papers}) == len(papers)          # rows are the record ids: no duplicates


def test_debate_pdf_once():
    assert crawl.parse_pdf_links(page("hp-debate.html")) == ["https://cms.neva.gov.in/NeVA/HPVS/FileStructures//AssemblyFiles/14/13/20261120/8.pdf"]
    assert crawl.parse_pdf_links(page("bla-debate-none.html")) == []


def test_question_type_codes():
    assert [crawl.qtype_code(c) for c in ("Starred Questions", "UnStarred Questions", "Short Notice Questions", "")] == ["S", "U", "SN", "X"]
