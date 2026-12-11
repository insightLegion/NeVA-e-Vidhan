import sys

import crawl
import to_files


def test_parts_cover_every_session_once(tmp_path, monkeypatch):
    sessions = [[15, s, f"S{s}"] for s in range(7, 0, -1)]          # newest first, as in houses.json
    monkeypatch.setattr(to_files, "HOUSES", {"x": {"sessions": sessions}})
    seen = []
    monkeypatch.setattr(crawl, "session_records", lambda hub, s, p: seen.append(p["sess"]) or [("x/1", {"kind": "sitting"})])
    for i in range(3):
        monkeypatch.setattr(sys, "argv", ["to_files.py", str(tmp_path), "x", "--part", f"{i}/3"])
        assert to_files.main() == 0
    assert sorted(seen) == list(range(1, 8))
    assert len(list((tmp_path / "x").glob("*.jsonl"))) == 7
