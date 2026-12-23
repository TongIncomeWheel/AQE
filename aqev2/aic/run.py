"""AIC run helper: the code steps of "run the AIC". The Chair (orchestrator) calls these; none of them votes.

    python aqev2/aic/run.py packet   [date]        build packet + slices
    python aqev2/aic/run.py check    <date>        validate every voice form (schema, coverage, figures)
    python aqev2/aic/run.py contest  <date>        round-1 tally -> contested.json (names QA must examine)
    python aqev2/aic/run.py asks     <date>        read challenges.json -> asks per voice (round 2)
    python aqev2/aic/run.py digest   <date>        what the Chair reads to write the CIO write-up (tally + voices' own words)
    python aqev2/aic/run.py facts    <date>        what the CIO view is built from: payoff, overlap with the book, the business, the picks' record
    python aqev2/aic/run.py assemble <date>        final tally by code; check chair.json; write dist/aic.json + aic.js + archive
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cio_facts as CF  # noqa: E402
import packet as PK  # noqa: E402
import tally as TL  # noqa: E402
import validate as V  # noqa: E402

DIST = HERE.parent / "dist"
VOICE_NAMES = {"oneil": "O'Neil", "minervini": "Minervini", "livermore": "Livermore", "elder-lens": "Elder", "seow": "Seow",
               "raschke": "Raschke", "wyckoff": "Wyckoff", "steenbarger": "Steenbarger (QA)"}
VOICE_LENS = {"oneil": "Leadership and the base (CAN SLIM)", "minervini": "Trend Template and the volatility contraction",
              "livermore": "The pivotal point and the line of least resistance", "elder-lens": "The Impulse System: weekly tide, daily wave",
              "seow": "Systematic trend trader: position and swing systems", "raschke": "Four setup types: test, retracement, climax, breakout",
              "wyckoff": "Structure, value, and effort versus result",
              "steenbarger": "Process and crowding: challenges the room, never votes"}


def jload(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def jdump(p, o):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")


def run_dir(ses):
    return HERE / "runs" / ses


def forms(ses):
    """valid forms only: {voice: doc}. A form that fails validation is not counted (loud in the report)."""
    d = run_dir(ses)
    pk = jload(d / "packet.json")
    scope = [n["ticker"] for n in pk["names"]]
    ok, bad = {}, {}
    for v in PK.VOICES:
        p = d / "forms" / f"{v}.json"
        parts = sorted((d / "forms" / v).glob("part[0-9][0-9].json"), key=lambda x: int("".join(c for c in x.stem if c.isdigit()) or 0)) if (d / "forms" / v).is_dir() else []
        if parts:                                          # merge the parts the voice wrote by hand
            try:
                docs = [jload(x) for x in parts]
                form = {"voice": v, "session": ses, "voice_note": next((x["voice_note"] for x in docs if "voice_note" in x), ""), "answers": [{k: v for k, v in a.items() if v is not None} for x in docs for a in x["answers"]]}
                jdump(p, form)
            except Exception as e:  # noqa: BLE001
                bad[v] = [f"parts unreadable: {e}"]
                continue
        if not p.exists():
            bad[v] = ["no form filed"]
            continue
        try:
            doc = jload(p)
        except Exception as e:  # noqa: BLE001
            bad[v] = [f"unreadable: {e}"]
            continue
        iss = V.check_form(ses, v, doc, scope)
        (bad if iss else ok)[v] = iss if iss else doc
    return pk, ok, bad


def round1(ok):
    r1 = {}
    for v, doc in ok.items():
        for a in doc["answers"]:
            r1.setdefault(a["ticker"], {})[v] = a["stance"]
    return r1


def cmd_check(ses):
    pk, ok, bad = forms(ses)
    for v in PK.VOICES:
        if v in ok:
            c = {s: sum(1 for a in ok[v]["answers"] if a["stance"] == s) for s in TL.STANCES}
            print(f"{v}: OK  ADVANCE {c['ADVANCE']} / HOLD {c['HOLD']} / SKIP {c['SKIP']}")
        else:
            print(f"{v}: {len(bad[v])} issue(s)")
            for i in bad[v][:25]:
                print("   -", i)
    return 0 if not bad else 1


def cmd_contest(ses):
    pk, ok, bad = forms(ses)
    if bad:
        print("Not every form is valid yet:", ", ".join(bad), "- run `check` and fix first (or proceed knowing those voices will not count).")
    r1 = round1(ok)
    ct = TL.contested(r1)
    d = run_dir(ses)
    jdump(d / "contested.json", {"session": ses, "rule": "3+ voices on ADVANCE, or 2+ on ADVANCE and 2+ on SKIP", "tickers": ct,
                                 "round1": {t: TL.counts(r1[t]) for t in ct}})
    print(f"{len(ct)} contested names -> contested.json: {', '.join(ct)}")
    # QA reads only these records (a big run's whole QA slice is too large to read): the contested names, in full.
    sd = d / "slices" / "steenbarger"
    recs = []
    for f in sorted(sd.glob("chunk*.json")):
        recs += [n for n in jload(f)["names"] if n["ticker"] in set(ct)]
    jdump(sd / "contested_names.json", {"voice": "steenbarger", "session": ses, "names": recs})
    print(f"wrote slices/steenbarger/contested_names.json ({len(recs)} records)")


def cmd_asks(ses):
    d = run_dir(ses)
    pk, ok, bad = forms(ses)
    r1 = round1(ok)
    ch = jload(d / "challenges.json")
    cont = jload(d / "contested.json")["tickers"]
    iss = V.check_challenges(ses, ch, cont)
    if iss:
        print("challenges.json has issues:")
        for i in iss:
            print(" -", i)
        sys.exit(1)
    asks = {}
    for c in ch["challenges"]:
        for v, st in r1.get(c["ticker"], {}).items():
            if st == c["target"]:
                asks.setdefault(v, {})[c["id"]] = {"ticker": c["ticker"], "stance": st}
    jdump(d / "rebuttal_asks.json", asks)
    for v, a in asks.items():
        mine = [c for c in ch["challenges"] if c["id"] in a]
        jdump(d / "asks" / f"{v}.json", {"voice": v, "session": ses, "challenges_addressed_to_you": [
            {"challenge_id": c["id"], "ticker": c["ticker"], "your_stance_now": a[c["id"]]["stance"], "severity": c["severity"], "point": c["point"]} for c in mine]})
    print(f"{len(ch['challenges'])} challenges -> asks for {len(asks)} voices: " + ", ".join(f"{v} ({len(a)})" for v, a in asks.items()))
    if not asks:
        print("No voice has anything to answer; skip round 2.")


def final_state(ses):
    """-> pk, ok forms, final stances, fatal-answered, rebuttals by (voice, cid), challenges"""
    d = run_dir(ses)
    pk, ok, bad = forms(ses)
    r1 = round1(ok)
    final = {t: dict(v) for t, v in r1.items()}
    ch = jload(d / "challenges.json") if (d / "challenges.json").exists() else {"challenges": [], "qa_note": "", "session": ses}
    V.upgrade(ch)
    asks = jload(d / "rebuttal_asks.json") if (d / "rebuttal_asks.json").exists() else {}
    reb, rbad = {}, {}
    for v, a in asks.items():
        p = d / "rebuttals" / f"{v}.json"
        if not p.exists():
            rbad[v] = ["no rebuttal filed (stance stays, challenges count as unanswered by this voice)"]
            continue
        doc = jload(p)
        iss = V.check_rebuttal(ses, v, doc, a)
        if iss:
            rbad[v] = iss
            continue
        for r in doc["replies"]:
            reb[(v, r["challenge_id"])] = r
            final[r["ticker"]][v] = r["stance_after"]
    fat = {}
    for c in ch["challenges"]:
        if c["severity"] != "fatal" or c["target"] != "ADVANCE":
            continue
        f = fat.setdefault(c["ticker"], {"fatal": 0, "answered": 0})
        f["fatal"] += 1
        standing = [v for (v, cid), r in reb.items() if cid == c["id"] and r["reply"] == "STANDS" and final[c["ticker"]].get(v) == "ADVANCE"]
        if standing:
            f["answered"] += 1
    return pk, ok, bad, r1, final, fat, reb, rbad, ch


def cmd_digest(ses):
    pk, ok, bad, r1, final, fat, reb, rbad, ch = final_state(ses)
    tl = TL.tally(final, fat)
    names = {n["ticker"]: n for n in pk["names"]}
    cnt = {s: sum(1 for t in tl.values() if t["verdict"] == s) for s in TL.STANCES}
    print(f"SESSION {ses}. {len(tl)} names: ADVANCE {cnt['ADVANCE']}, HOLD {cnt['HOLD']}, SKIP {cnt['SKIP']}. Voices counted: {len(ok)} of 7; not counted: {', '.join(bad) or 'none'}; rebuttal problems: {rbad or 'none'}")
    print("MARKET:", json.dumps(pk["market"], ensure_ascii=False)[:1800])
    print("QA NOTE:", ch.get("qa_note"))
    for v, d in ok.items():
        print(f"VOICE NOTE {v}: {d['voice_note']}")
    order = sorted(tl, key=lambda t: (-tl[t]["counts"]["ADVANCE"], tl[t]["counts"]["SKIP"], t))
    print("\nADVANCE NAMES AND NEAR-MISSES (verdict, counts, then each voice's own words)")
    for t in order:
        x = tl[t]
        if x["verdict"] != "ADVANCE" and x["counts"]["ADVANCE"] < 3:
            continue
        n = names[t]
        print(f"\n## {t} {n['name']} | {x['verdict']} {x['strength']} {x['counts']} {x['note'] or ''} | {'; '.join(n['from'])} | close {n['close']} | levels {json.dumps(n['levels'])}")
        for v, d in ok.items():
            a = next(a for a in d["answers"] if a["ticker"] == t)
            st = final[t][v]
            print(f"  [{v}] {a['stance']}->{st} c{a['conviction']}: FOR {a['case_for']} | AGAINST {a['case_against']} | ACTS {a['acts_when']} | WRONG {a['wrong_if']}")
        for c in ch["challenges"]:
            if c["ticker"] == t:
                print(f"  QA {c['id']} {c['severity']} -> {c['target']}: {c['point']}")
                for (v, cid), r in reb.items():
                    if cid == c["id"]:
                        print(f"     reply {v} {r['reply']}->{r['stance_after']}: {r['answer']}")
    print("\nNAMES THAT ARE NOT ADVANCE: HOLD/SKIP counts are in the tally; the Chair writes hold_note and pass_note from the counts below")
    print("HOLD:", ", ".join(t for t in tl if tl[t]["verdict"] == "HOLD"))
    print("SKIP:", ", ".join(t for t in tl if tl[t]["verdict"] == "SKIP"))


def num_bag(obj):
    bag = set()
    V.harvest(obj, bag)
    return V.allowed(bag)


def run_charts(tickers, ses):
    """Last 100 sessions per name up to the run's session, from the AQEv2 price file, frozen into aic.json so the Verdicts
    page never depends on whichever scan files happen to be loaded later (PM, 3 Dec: many names had no chart)."""
    import pandas as pd
    panel = HERE.parent / "data" / "panel_daily.parquet"
    if not panel.exists():
        # Cloud runs have no price file: freeze the same 100-session bars the Daily Scan and Entry Scanner files already carry.
        out, miss = {}, []
        files = []
        for nm in ("scan.json", "entry_scanner.json"):
            try:
                files.append(json.loads((DIST / nm).read_text(encoding="utf-8")).get("charts") or {})
            except Exception:  # noqa: BLE001
                files.append({})
        for t in tickers:
            c = next((f[t] for f in files if t in f), None)
            if c and c.get("d") and c["d"][-1] <= ses:
                out[t] = c
            else:
                miss.append(t)
        return out, (f"no price file on disk and no bars in the scan files for: {', '.join(miss)}" if miss else None)
    df = pd.read_parquet(panel, columns=["date", "ticker", "open", "high", "low", "close", "volume"])
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["ticker"].isin(set(tickers)) & (df["date"] <= pd.Timestamp(ses))].sort_values(["ticker", "date"])
    out = {}
    for t, g in df.groupby("ticker", sort=False):
        g = g.copy()
        for n in (20, 50, 200):
            g[f"s{n}"] = g["close"].rolling(n, min_periods=n).mean()
        g = g.tail(100)
        r2 = lambda col: [None if pd.isna(x) else round(float(x), 2) for x in g[col]]
        out[t] = {"d": [str(x.date()) for x in g["date"]], "o": r2("open"), "h": r2("high"), "l": r2("low"), "c": r2("close"),
                  "v": [None if pd.isna(x) else int(x) for x in g["volume"]], "s20": r2("s20"), "s50": r2("s50"), "s200": r2("s200")}
    return out, None


def cmd_facts(ses):
    d = run_dir(ses)
    pk, _, _, _, final, fat, *_ = final_state(ses)
    tl = TL.tally(final, fat)
    adv = [t for t in tl if tl[t]["verdict"] == "ADVANCE"]
    lv = jload(d / "cio_levels.json") if (d / "cio_levels.json").exists() else {}
    bag = num_bag(pk)
    for t, x in lv.items():
        b = V.bad_numbers(f"{x['buy']} {x['stop']}", bag)
        if b:
            print(f"cio_levels.json {t}: figure not in the packet: {', '.join(b)}")
            sys.exit(1)
    f = CF.build(ses, pk, adv, lv, fetch=CF.fmp)
    jdump(d / "cio_facts.json", f)
    print(f"CIO facts {ses} {f['status']}{': ' + f['reason'] if f['reason'] else ''}")
    print(json.dumps(f, ensure_ascii=False))


def cmd_assemble(ses):
    d = run_dir(ses)
    pk, ok, bad, r1, final, fat, reb, rbad, ch = final_state(ses)
    if len(ok) < 5:
        print(f"Only {len(ok)} of 7 voices have valid forms: no committee. Fix the forms first.")
        sys.exit(1)
    tl = TL.tally(final, fat)
    cnt = {s: sum(1 for t in tl.values() if t["verdict"] == s) for s in TL.STANCES}
    total = len(tl)
    tally_nums = num_bag({"counts": cnt, "total": total, "voters": len(ok), "per": tl})
    chair = jload(d / "chair.json")
    facts = jload(d / "cio_facts.json") if (d / "cio_facts.json").exists() else None
    iss = V.check_chair(ses, chair, num_bag(pk), tally_nums | (num_bag(facts) if facts else set()))
    adv = [t for t in tl if tl[t]["verdict"] == "ADVANCE"]
    have = [n["ticker"] for n in chair.get("advance_notes", [])]
    if sorted(adv) != sorted(have):
        iss.append(f"advance_notes must cover exactly the ADVANCE names {sorted(adv)}; has {sorted(have)}")
    iss += V.check_cio(chair, adv, facts)
    if iss:
        print("chair.json has issues:")
        for i in iss:
            print(" -", i)
        sys.exit(1)

    now = datetime.now(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M SGT")
    names_out = []
    pnames = {n["ticker"]: n for n in pk["names"]}
    for t, p in pnames.items():
        x = tl[t]
        stances = {}
        for v, d_ in ok.items():
            a = next(a for a in d_["answers"] if a["ticker"] == t)
            stances[v] = {"stance": final[t][v], "first_stance": a["stance"], "conviction": a["conviction"], "case_for": a["case_for"],
                          "case_against": a["case_against"], "acts_when": a["acts_when"], "wrong_if": a["wrong_if"], "cannot_see": a.get("cannot_see")}
        chs = []
        for c in ch["challenges"]:
            if c["ticker"] == t:
                chs.append({**c, "replies": [{"voice": v, "reply": r["reply"], "stance_after": r["stance_after"], "answer": r["answer"]} for (v, cid), r in reb.items() if cid == c["id"]]})
        agree = [s["conviction"] for s in stances.values() if s["stance"] == x["verdict"]]
        sc = p.get("scan") or {}
        names_out.append({"ticker": t, "name": p["name"], "sector": p["sector"], "industry": p["industry"], "close": p["close"], "from": p["from"],
                          "in_scan": p["in_lists"]["scan"], "in_entry_scanner": p["in_lists"]["entry_scanner"],
                          "in_leadership": bool(p["in_lists"].get("leadership")), "scan_list": sc.get("list"), "scan_rank": sc.get("rank"),
                          "setup": sc.get("setup") or (p.get("entry") or {}).get("setup"), "entry_setup": (p.get("entry") or {}).get("setup") if p["in_lists"]["entry_scanner"] else None,
                          "themes": (p.get("themes") or {}).get("names") or [], "levels": p["levels"], "missing": p["missing"],
                          "verdict": x["verdict"], "strength": x["strength"], "counts": x["counts"], "voters": x["voters"], "note": x["note"],
                          "avg_conviction": round(sum(agree) / len(agree), 1) if agree else None,
                          "stances": stances, "challenges": chs})
    order = {"ADVANCE": 0, "HOLD": 1, "SKIP": 2}
    names_out.sort(key=lambda n: (order[n["verdict"]], -n["counts"]["ADVANCE"], n["counts"]["SKIP"], n["ticker"]))
    voices_out = []
    for v, d_ in ok.items():
        mine = [(a["conviction"], a["ticker"]) for a in d_["answers"] if next(n for n in names_out if n["ticker"] == a["ticker"])["stances"][v]["first_stance"] == "ADVANCE"]
        mine.sort(key=lambda x: (-x[0], x[1]))
        c = {s: sum(1 for a in d_["answers"] if a["stance"] == s) for s in TL.STANCES}
        voices_out.append({"id": v, "name": VOICE_NAMES[v], "lens": VOICE_LENS[v], "voice_note": d_["voice_note"], "counts": c, "shortlist": [t for _, t in mine]})
    sc = pk["scope"]
    lp_n = (f", {sc['leadership_pass']} from the Leadership pass ({sc.get('leadership_only', 0)} of them on no other list)"
            if sc.get("leadership_pass") else "")   # packets before 17 Dec have no Leadership pass
    counts_sentence = (f"{total} names reviewed ({sc['daily_scan']} from the Daily Scan, {sc['entry_scanner_setup']} from the Entry Scanner's set-up layer, {sc['both']} on both{lp_n}): "
                       f"{cnt['ADVANCE']} advance, {cnt['HOLD']} hold, {cnt['SKIP']} skip.")
    out = {"status": "OK" if not bad and not rbad and pk["status"] == "OK" else "PARTIAL",
           "reason": "; ".join(x for x in [pk["reason"] if pk["status"] != "OK" else None,
                                           f"voices not counted: {', '.join(bad)}" if bad else None,
                                           f"round-2 answers not counted: {', '.join(rbad)}" if rbad else None] if x) or None,
           "session": ses, "run_at": now, "packet_built_at": pk["built_at"], "scope": sc, "voters": len(ok), "counts": cnt, "total": total, "counts_sentence": counts_sentence,
           "rules": {"tally": [
               "Seven deciding voices answer every name blind. The QA seat never votes.",
               "A voice's final stance is its stance after round 2: it keeps it (stands) or moves it (concedes) when the QA seat challenges its camp.",
               "ADVANCE needs at least 3 of 7 voices on ADVANCE (PM, 2 Dec), more of them on advance than on skip, and every fatal QA challenge on the name answered by a voice that still stands on ADVANCE.",
               "SKIP needs at least 4 of 7 on SKIP. Everything else, ties included, is HOLD.",
               "At least 5 of 7 voices must have answered a name, else it is HOLD.",
               "Strength: for an advance, 6 or 7 of 7 is Strong, 5 is Majority and 3 or 4 is Narrow; for a hold or skip, 6 or 7 is Strong, 4 or 5 is Majority, fewer is Split."],
               "advance_need": TL.NEED_ADVANCE, "skip_need": TL.NEED_SKIP,
               "scope": sc["rule"], "cadence": "On demand: runs only when the PM says run the AIC."},
           "market": pk["market"], "chair": chair, "cio_facts": facts, "voices": voices_out,
           "qa": {"id": "steenbarger", "name": VOICE_NAMES["steenbarger"], "note": ch.get("qa_note"), "challenges": ch["challenges"]},
           "names": names_out}
    charts, why = run_charts([n["ticker"] for n in names_out], ses)
    if why:
        out["status"] = "PARTIAL"
        out["reason"] = "; ".join(x for x in [out["reason"], f"charts not drawn: {why}"] if x)
    out["charts"] = charts
    jdump(HERE / "archive" / f"{ses}.json", out)
    (DIST / "aic.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (DIST / "aic.js").write_text("window.AQE_AIC=" + json.dumps(out, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"AIC {ses} {out['status']}: {counts_sentence}")
    if out["reason"]:
        print("NOTE:", out["reason"])
    print(f"wrote dist/aic.json, dist/aic.js, aic/archive/{ses}.json")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    cmd = sys.argv[1]
    ses = sys.argv[2] if len(sys.argv) > 2 else None
    if cmd == "packet":
        sys.argv = ["packet.py"] + ([ses] if ses else [])
        PK.main()
    elif cmd == "check":
        sys.exit(cmd_check(ses))
    elif cmd == "contest":
        cmd_contest(ses)
    elif cmd == "asks":
        cmd_asks(ses)
    elif cmd == "facts":
        cmd_facts(ses)
    elif cmd == "digest":
        cmd_digest(ses)
    elif cmd == "assemble":
        cmd_assemble(ses)
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
