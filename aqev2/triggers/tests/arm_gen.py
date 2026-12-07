"""Cases for the ARM ALERTS browser check (ui_arm.js): which ticks to arm, and what the PYTHON side (armed.py + tier.py, as the monitor runs them)
answers for every armed stock, so the page's trArmExpand / trStock must agree with the monitor.

  python3 arm_gen.py <out_dir> <triggers_status.json>

    ticks.json    the shortlist the page is given: 30 candidate names that are not in the book yet, 2 names with no level, 1 name nowhere
    armed.json    the armed set the monitor would read (built from the book's candidates, as trArmBuild builds it)
    expect.json   {ticker: tile answer} for every armed stock, and {"_triggers": {id: expanded trigger}}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import armed as AR  # noqa: E402
import check  # noqa: E402
import tier  # noqa: E402

BOOK = HERE.parents[1] / "dist" / "triggers.json"


def main(out_dir: str, status_path: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    status = json.loads(Path(status_path).read_text(encoding="utf-8"))
    C = book["candidates"]
    in_book = {s["ticker"] for s in book["stocks"]}
    free = [tk for tk in sorted(C["names"]) if tk not in in_book]
    mod = [tk for tk in free if "std" not in C["names"][tk]][::7][:28]       # names with a module's own levels
    std = [tk for tk in free if "std" in C["names"][tk]][::97][:4]            # names on the desk's standard levels (PM, 7 Dec)
    picks = sorted(mod + std)
    none = sorted(C["none"])[:2]   # (every listed name has a level now unless its chart cannot be read)
    ticks = [{"t": tk, "name": tk, "src": "test", "why": "", "ses": C["session"], "at": "2026-12-07 14:00"} for tk in picks + none + ["ZZZNOWHERE"]]
    ent = {tk: AR.cand_entry(C, tk) for tk in picks}
    armed = {"version": 1, "armed_at": "Mon 07 Dec 14:05 SGT", "armed_at_iso": "2026-12-07T06:05:00.000Z", "session": C["session"], "tickers": [t["t"] for t in ticks],
             "names": {tk: {"stock": ent[tk]["stock"], "triggers": ent[tk]["triggers"], "from": "test"} for tk in picks},
             "none": {tk: "; ".join(C["none_reasons"][i] for i in C["none"][tk]) for tk in none}, "counts": {}}
    b2 = json.loads(json.dumps(book))
    info = AR.apply(b2, json.loads(json.dumps(armed)))
    at_build = (book.get("at_build") or {}).get("items") or {}
    stocks = {s["ticker"]: s for s in b2["stocks"]}
    items = dict(at_build)
    for t in b2["triggers"]:
        if t.get("armed") and t["id"] not in items:
            r = stocks[t["ticker"]].get("ref") or {}
            if r.get("close") is not None:
                items[t["id"]] = check.evaluate(t, {"price": r["close"], "high": r.get("high"), "low": r.get("low"), "volume": r.get("volume"), "date": r.get("close_date"),
                                                    "prev_close": r.get("prev_close")}, {"phase": "closed", "session_date": r.get("close_date") or b2.get("session"), "frac": 1.0,
                                                                                         "checked_at": b2.get("built_at")})
    items.update(status.get("items") or {})
    by: dict = {}
    for t in b2["triggers"]:
        if t["scope"] != "market":
            by.setdefault(t["ticker"], []).append(t)
    mac = tier.macro_contradicts([t for t in b2["triggers"] if t["scope"] == "market"], items)
    exp = {}
    for tk in picks:
        r = tier.stock_state(stocks[tk], by.get(tk, []), items, mac, True, (status.get("vol") or {}).get(tk))
        exp[tk] = {k: r.get(k) for k in ("cls", "word", "reason", "lvl", "stop", "px", "pace", "gate_hold")}
    exp["_triggers"] = {t["id"]: t for t in b2["triggers"] if t.get("armed") and t["ticker"] in picks}
    exp["_info"] = info
    exp["_none_n"] = len(none) + 1
    exp["_module_names"] = sorted(mod)
    exp["_std_names"] = sorted(std)
    (out / "ticks.json").write_text(json.dumps(ticks), encoding="utf-8")
    (out / "armed.json").write_text(json.dumps(armed), encoding="utf-8")
    (out / "expect.json").write_text(json.dumps(exp, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
