"""The desk page reads the live files through the GitHub connector, which refuses a file over about 1 MB (PM, 22 Dec 2026)."""
import json

import monitor as M


def _files(tmp_path, status):
    M.write_files(status, tmp_path / "triggers_status.json")
    return {n: json.loads((tmp_path / n).read_text()) for n in ("triggers_status.json", "live_status.json", "live_levels.json")}


def test_the_page_files_together_hold_the_whole_status(tmp_path):
    st = {"checked_at_iso": "2026-12-22T21:00:00+08:00", "session_date": "2026-12-22", "cockpit": {"status": "OK"}, "pushes": {"items": []}, "names": {"BB": {"tier": "go"}}}
    f = _files(tmp_path, st)
    assert "names" not in f["live_status.json"]
    assert {**f["live_status.json"], "names": f["live_levels.json"]["names"]} == f["triggers_status.json"]


def test_an_oversize_live_file_keeps_the_cockpit_and_the_alerts_and_says_what_it_dropped(tmp_path):
    st = {"checked_at_iso": "x", "cockpit": {"status": "OK"}, "pushes": {"items": [1]}, "signals": {}, "log": ["x" * 1000] * 1000, "names": {}}
    f = _files(tmp_path, st)
    live = f["live_status.json"]
    assert (tmp_path / "live_status.json").stat().st_size < M.PAGE_FILE_MAX
    assert live["cockpit"] and live["pushes"] and "log" not in live and "log" in live["page_file_note"]
