"""AQEv2 -- EV Finder calibration: prove the replica against the peer's 21 Nov 2026 list.

    python aqev2/ev_calibrate.py             (repo root; no arguments)

Runs aqev2/ev_finder.py AS OF 20 Nov 2026 (that day's close; fundamentals and consensus are today's FMP
figures, the only ones FMP serves) and compares with his 447 ranked names
(aqev2/archive/ev_finder/2026-11-21_published.json):

  Spearman rank correlation of raw rank (on the overlap, both re-ranked within it), median absolute error
  of pw_3y_return and bear_3y_total, label agreement, Top-10 overlap, his names we did not rank (and the
  stage that dropped them), our names he did not rank.

Tuning: ONLY the undisclosed assumptions (ev_finder.ASSUMPTIONS, gaps (a)-(f) + the rank-score scale) are
searched, by coordinate descent on a fixed grid. No number his write-up states is touched (ev_finder.STATED).
Writes aqev2/archive/ev_finder/calibration_2026-11-21.json.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ev_finder as ev  # noqa: E402

PUBLISHED = ev.ARCHIVE / "2026-11-21_published.json"
OUT = ev.ARCHIVE / "calibration_2026-11-21.json"
AS_OF = "2026-11-20"

GRID = {
    "fade_keep": [0.285],   # pinned: reproduces his tied names exactly (30% -> 14.1% / -26.1%)
    "bull_growth_add": [0.0, 0.025, 0.05, 0.10],
    "pe_at_10pct": [12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 25.0],
    "pe_per_pp": [0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0],
    "memory_mid_margin": [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50],
    "evs_at_10pct": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0],
    "evs_per_pp": [0.0, 0.025, 0.05, 0.1, 0.2],
    "evs_hi": [8.0, 10.0, 15.0, 20.0],
    "evs_noprofit_haircut": [0.5, 0.7, 0.85, 1.0],
    "rev_bull_multiple": [1.0, 1.1, 1.25],
    "gq_w_growth": [0.4, 0.5, 0.6, 0.7, 0.8],
    "gq_growth_full": [0.2, 0.25, 0.3, 0.4, 0.5],
    "gq_w_next": [0.3, 0.45, 0.6],
    "gq_w_consist": [0.1, 0.25, 0.4],
    "gq_w_piotroski": [0.2, 0.4, 0.6],
    "gq_w_altman": [0.1, 0.3, 0.5],
    "lev_max_netdebt_ebitda": [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 12.0],
    "lev_min_int_cover": [0.5, 1.0, 1.5, 2.0, 3.0, 5.0],
    "lev_min_runway_years": [0.5, 1.0, 2.0],
    "value_lo": [-0.20, -0.10, 0.0, 0.05],
    "value_hi": [0.15, 0.20, 0.25, 0.30, 0.40],
    "down_lo": [-1.0, -0.90, -0.80, -0.60],
    "down_hi": [-0.10, -0.20, -0.30],
}


def _spearman(a, b):
    n = len(a)
    if n < 3:
        return None

    def rk(x):
        order = sorted(range(n), key=lambda i: x[i])
        r = [0.0] * n
        i = 0
        while i < n:
            j = i
            while j + 1 < n and x[order[j + 1]] == x[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r

    ra, rb = rk(a), rk(b)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return cov / (va * vb) if va and vb else None


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


HIS_FUNNEL = {"universe": 2234, "passed_filters": 2085, "after_routing": 1368, "growth_pass": 484, "ranked": 447}


def metrics(rows, his, funnel=None):
    ours = {r["ticker"]: r for r in rows}
    hmap = {h["ticker"]: h for h in his}
    ov = [t for t in hmap if t in ours]
    out = {"his_ranked": len(his), "ours_ranked": len(rows), "overlap": len(ov)}
    if len(ov) < 3:
        return out
    out["spearman_raw_rank"] = _spearman([hmap[t]["raw_rank"] for t in ov], [ours[t]["raw_rank"] for t in ov])
    out["spearman_pw_3y_return"] = _spearman([hmap[t]["pw_3y_return"] for t in ov], [ours[t]["pw_3y_return"] for t in ov])
    out["spearman_bear_3y_total"] = _spearman([hmap[t]["bear_3y_total"] for t in ov], [ours[t]["bear_3y_total"] for t in ov])
    out["median_abs_err_pw_3y_return"] = _median([abs(hmap[t]["pw_3y_return"] - ours[t]["pw_3y_return"]) for t in ov])
    out["median_abs_err_bear_3y_total"] = _median([abs(hmap[t]["bear_3y_total"] - ours[t]["bear_3y_total"]) for t in ov])
    rg = [abs(hmap[t]["next_fy_rev_growth"] - ours[t]["next_fy_rev_growth"]) for t in ov
          if hmap[t].get("next_fy_rev_growth") is not None and ours[t].get("next_fy_rev_growth") is not None]
    out["median_abs_err_next_fy_rev_growth"] = _median(rg)
    for meth in ("Revenue", "Earnings"):
        sub = [abs(hmap[t]["pw_3y_return"] - ours[t]["pw_3y_return"]) for t in ov
               if hmap[t]["valuation_method"].startswith(meth) and ours[t]["valuation_method"].startswith(meth)]
        out[f"median_abs_err_pw_{meth.lower()}_method"] = _median(sub)
        out[f"n_{meth.lower()}_method_both"] = len(sub)   # data check: same fiscal years, same consensus?
    out["label_agreement"] = sum(hmap[t]["label"] == ours[t]["label"] for t in ov) / len(ov)
    out["hurdle_label_agreement"] = sum(hmap[t]["label"].split(" +")[0] == ours[t]["label"].split(" +")[0] for t in ov) / len(ov)
    out["high_bear_flag_agreement"] = sum(("HIGH BEAR" in hmap[t]["label"]) == ours[t]["high_bear_risk"] for t in ov) / len(ov)
    out["method_agreement"] = sum(hmap[t]["valuation_method"] == ours[t]["valuation_method"] for t in ov) / len(ov)
    his10 = {h["ticker"] for h in his if h.get("slot")}
    our10 = {r["ticker"] for r in rows if r.get("slot")}
    out["top10_overlap"] = len(his10 & our10)
    out["top10_his"] = sorted(his10, key=lambda t: hmap[t]["slot"])
    out["top10_ours"] = sorted(our10, key=lambda t: ours[t]["slot"])
    his20 = {h["ticker"] for h in his if h["raw_rank"] <= 20}
    our20 = {r["ticker"] for r in rows if r["raw_rank"] <= 20}
    out["raw_top20_overlap"] = len(his20 & our20)
    if funnel:
        out["filter_pass_rate"] = funnel["passed_filters"] / funnel["universe"]
        out["growth_pass_rate"] = funnel["growth_pass"] / funnel["after_routing"]
    return out


def loss(m):
    if "spearman_raw_rank" not in m:
        return 9.0
    cover = m["overlap"] / m["his_ranked"]
    return ((1 - m["spearman_raw_rank"]) + 4 * m["median_abs_err_pw_3y_return"]
            + 2 * (m.get("median_abs_err_pw_revenue_method") or 0) + 1.5 * m["median_abs_err_bear_3y_total"]
            + 0.5 * (1 - m["label_agreement"]) + 0.5 * (1 - cover)
            + 0.3 * abs(m["ours_ranked"] - m["his_ranked"]) / m["his_ranked"]
            + 0.5 * (1 - m["raw_top20_overlap"] / 20) + 0.3 * (1 - m["top10_overlap"] / 10)
            # stay on his funnel: share passing the hard filters (93%) and the growth tests (35%)
            + 2.0 * abs(m.get("filter_pass_rate", 0.933) - 0.933) + 1.0 * abs(m.get("growth_pass_rate", 0.354) - 0.354))


def why_missing(t, res):
    if t not in res["scr"]:
        return "not in FMP's screener (NYSE/Nasdaq/AMEX, market cap > $300m) today"
    if t not in res["cands"]:
        return "symbol/fund screen (not plain letters, fund- or SPAC-like name, or price far under $5)"
    if t in res["uwhy"]:
        return "universe: " + res["uwhy"][t]
    st = res["detail"].get("stage", {}).get(t)
    if st:
        return st
    ex = res["detail"]["excluded_names"].get(t)
    if ex:
        return "data check: " + ex
    return "unknown"


def main() -> int:
    t0 = time.time()
    doc = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    his = doc["items"]
    print("calibration: gathering as of", AS_OF, flush=True)
    res = ev.run(as_of=AS_OF)
    gather_s = time.time() - t0
    args = (res["as_of"], res["uni"], res["f1"], res["f2"], res["f3"], res["edg"])

    def ev_at(A):
        rows, funnel, detail = ev.model(*args, A)
        return rows, funnel, detail, metrics(rows, his, funnel)

    A0 = dict(ev.ASSUMPTIONS)
    rows, funnel, detail, m0 = ev_at(A0)
    print("start:", {k: m0.get(k) for k in ("overlap", "spearman_raw_rank", "median_abs_err_pw_3y_return",
                                             "median_abs_err_bear_3y_total", "label_agreement", "top10_overlap")}, flush=True)
    best, best_l = dict(A0), loss(m0)
    for sweep in range(3):
        improved = False
        for k, vals in GRID.items():
            for val in vals:
                if val == best[k]:
                    continue
                cand = {**best, k: val}
                l = loss(ev_at(cand)[3])
                if l < best_l - 1e-6:
                    best, best_l, improved = cand, l, True
            print(f"  sweep {sweep + 1} {k} = {best[k]}  loss {best_l:.4f}", flush=True)
        if not improved:
            break
    rows, funnel, detail, m = ev_at(best)
    res["rows"], res["funnel"], res["detail"] = rows, funnel, detail
    ours = {r["ticker"]: r for r in rows}
    hmap = {h["ticker"]: h for h in his}
    missing = {t: why_missing(t, res) for t in hmap if t not in ours}
    extra = {t: {"raw_rank": ours[t]["raw_rank"], "pw_3y_return": round(ours[t]["pw_3y_return"], 4)}
             for t in ours if t not in hmap}
    miss_by = {}
    for w in missing.values():
        key = w.split(":")[0] if not w.startswith("not in FMP") else "not in FMP's screener"
        miss_by[key] = miss_by.get(key, 0) + 1
    cmp = sorted([{"ticker": t, "his_rank": hmap[t]["raw_rank"], "our_rank": ours[t]["raw_rank"],
                   "his_pw": round(hmap[t]["pw_3y_return"], 4), "our_pw": round(ours[t]["pw_3y_return"], 4),
                   "his_bear": round(hmap[t]["bear_3y_total"], 4), "our_bear": round(ours[t]["bear_3y_total"], 4),
                   "his_label": hmap[t]["label"], "our_label": ours[t]["label"],
                   "his_method": hmap[t]["valuation_method"], "our_method": ours[t]["valuation_method"]}
                  for t in hmap if t in ours], key=lambda x: x["his_rank"])
    s = m.get("spearman_raw_rank") or 0
    verdict = ("strong" if s >= 0.7 else "moderate" if s >= 0.5 else "weak") + " rank agreement"
    out = {
        "run_at": datetime.now(ev.SGT).strftime("%Y-%m-%d %H:%M SGT"), "as_of": AS_OF,
        "compared_with": str(PUBLISHED.relative_to(ev.HERE.parent)),
        "plain_english": (f"On the {m['overlap']} names both lists rank, our raw rank agrees with his at Spearman "
                          f"{s:.2f} ({verdict}). Expected 3y return differs by a median {m['median_abs_err_pw_3y_return']:.1%} "
                          f"a year, the bear case by a median {m['median_abs_err_bear_3y_total']:.1%}. Labels agree on "
                          f"{m['label_agreement']:.0%}. {m['top10_overlap']} of his Top 10 are in our Top 10 ({m['raw_top20_overlap']} of his top 20 in our "
                          f"top 20). We rank {m['ours_ranked']} names to his {m['his_ranked']}; {len(missing)} of his are not in "
                          f"ours ({', '.join(f'{v} {k}' for k, v in sorted(miss_by.items(), key=lambda kv: -kv[1]))}). "
                          f"Exact match is not expected: his estimates are Yahoo's (pulled 24 Oct - 21 Nov), ours are FMP's "
                          f"as of today, and FMP's screener is today's list."),
        "run_date": "2026-11-21", "status": "OK",
        "metrics_start": m0,
        "metrics": {**m, "median_abs_err_pw": m.get("median_abs_err_pw_3y_return"),
                    "median_abs_err_bear": m.get("median_abs_err_bear_3y_total"),
                    "label_agreement_pct": 100 * m["label_agreement"] if m.get("label_agreement") is not None else None}, "loss_start": loss(m0), "loss_final": best_l,
        "assumptions_start": A0, "assumptions_final": best,
        "assumptions_changed": {k: {"from": A0[k], "to": best[k]} for k in best if best[k] != A0[k]},
        "tuned_only": "ev_finder.ASSUMPTIONS (undisclosed gaps (a)-(f) and the rank-score scale). ev_finder.STATED untouched.",
        "funnel": funnel,
        "his_names_we_did_not_rank": {"count": len(missing), "by_stage": miss_by, "names": missing},
        "our_names_he_did_not_rank": {"count": len(extra), "names": extra},
        "overlap_detail": cmp,
        "seconds": {"gather": round(gather_s), "total": round(time.time() - t0)},
    }
    OUT.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(out["plain_english"])
    print("assumptions changed:", out["assumptions_changed"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
