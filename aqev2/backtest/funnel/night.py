"""One past night of the REAL funnel, with the desk's own code: sectors, themes, industries, the Entry Scanner, the money rule, the Execution List.
    python3 night.py check 22on  rebuild the 21 and 22 Dec 2026 closes from prices alone and compare with the committed lists (no returns read)
Only the inputs are handed over (prices cut to that close, a stock list, no earnings calendar, no committee, no Weather word); no rule is written here."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(AQ.parent), str(AQ), str(AQ / "triggers"), str(AQ / "daily_scan")]
import entry_scanner as ES  # noqa: E402  (first: tags.py needs chart_scans/engine.py under the name "engine")
sys.modules.pop("engine", None); sys.path.insert(0, str(AQ))   # from here on "engine" is the aqev2/engine package, as in the desk's build
from engine import themes as TH, baskets as _VB  # noqa: E402
import market_v2 as MV, brief as BR, stages as SG, tactics as TC, execution_list as EL  # noqa: E402
import importlib.util as _iu  # two files are called leadership.py; the money rule reads aqev2/leadership.py
_sp = _iu.spec_from_file_location("desk_leadership", AQ / "leadership.py"); LD = _iu.module_from_spec(_sp); _sp.loader.exec_module(LD)
THEMES = SG.theme_members()

def desk(panel, uni, themes_on):
    """The parts of data.json the funnel reads."""
    st = MV.stages(panel, [e for e, _ in BR.SECTORS] + ["SPY"])
    sec = BR._sectors(panel, uni, st if "sectors" in st else {"sectors": st})
    tb = TH.compute_theme_block(panel) if themes_on else {"status": "OK", "baskets": []}
    return {"meta": {"session": str(panel.date.max().date())}, "brief": {"status": "OK", "sectors": sec}, "themes": tb if tb.get("status") == "OK" else {"status": "OK", "baskets": []},
            "stock_industries": MV.industry_funnel(panel, uni), "journal": {"one_r_usd": 620.0}}

def scanner(panel, uni, data, tmp):
    """entry_scanner.run on that night: only its file paths and its two network reads are replaced."""
    tmp = Path(tmp); (tmp / "dist").mkdir(exist_ok=True, parents=True)
    panel.to_parquet(tmp / "p.parquet", index=False); (tmp / "u.json").write_text(json.dumps({"tickers": uni})); (tmp / "d.json").write_text(json.dumps(data, default=str))
    ES.PANEL, ES.UNIVERSE, ES.DATA, ES.OUT, ES.ARCH, ES.AQ = tmp / "p.parquet", tmp / "u.json", tmp / "d.json", tmp / "dist/es.json", tmp / "arch", tmp
    ES.earnings_calendar = lambda s: ({}, {"status": "OK"}); ES.GR.load_reads = lambda *a, **k: ({}, {"status": "OK"})
    off = lambda *a, **k: {"status": "NOT RUN"}; ES.WS.build = off; ES.LP.build = off
    return ES.run()["rows"]

def night(panel, uni, themes_on=True, tmp=None, held=()):
    """panel: daily bars up to and including the close. -> (the Execution List document, every scanner row, the money rule, levels function)"""
    data = desk(panel, uni, themes_on)
    with tempfile.TemporaryDirectory() as t: rows = scanner(panel, uni, data, tmp or t)
    L = LD.build(panel, data)
    if not themes_on: L["leaders_short_themes"] = []
    mt = SG.money_table(L, data["brief"]["sectors"].get("strong_etfs"))
    money = lambda r: SG.money_for((uni.get(r["ticker"]) or {}).get("gics_etf"), (THEMES.get(r["ticker"]) or []) if themes_on else [], mt)
    by = {}; sub = panel[panel.ticker.isin({r["ticker"] for r in rows})]
    for t, g in sub.groupby("ticker"):
        g = g.sort_values("date").tail(260); by[t] = [{"d": str(d)[:10], "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": float(v)} for d, o, h, l, c, v in zip(g.date, g.open, g.high, g.low, g.close, g.volume)]
    lev = lambda tk, r, buy: TC.levels_for(tk, by.get(tk) or [], r, buy)
    return EL.build(rows, str(panel.date.max().date()), money, lev, held=held), rows, money, lev

if __name__ == "__main__":
    P = pd.read_parquet(AQ / "data/panel_daily.parquet"); P["date"] = pd.to_datetime(P["date"]).astype("datetime64[ns]"); U = json.loads((AQ / "data/universe.json").read_text())["tickers"]
    day, ref, on = {"22on": ("2026-12-22", "5d15a90", True), "22off": ("2026-12-22", "5d15a90", False), "21on": ("2026-12-21", "41747e3", True), "21off": ("2026-12-21", "41747e3", False)}[sys.argv[2]]
    real = json.loads(subprocess.run(["git", "show", f"{ref}:aqev2/dist/execution_list.json"], capture_output=True, text=True, cwd=AQ.parent).stdout)
    a = {x["ticker"]: x for x in real["names"] if x.get("on_his_rules")}
    doc, rows, _, _ = night(P[P.date <= day], U, on); b = {x["ticker"]: x for x in doc["names"]}
    same = [t for t in a if t in b and a[t]["setup"]["name"] == b[t]["setup"]["name"] and [x["level"] for x in a[t]["breaks"] + a[t]["supports"]] == [x["level"] for x in b[t]["breaks"] + b[t]["supports"]]]
    print(day, "themes on" if on else "themes off", "| real", len(a), real["session"], "| rebuilt", len(b), "| on both", len(set(a) & set(b)), "| same set-up and levels", len(same), "| missing", sorted(set(a) - set(b)), "| extra", sorted(set(b) - set(a)), "| funnel", doc["funnel"], flush=True)
