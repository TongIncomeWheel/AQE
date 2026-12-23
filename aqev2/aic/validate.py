"""AIC form validation, by code: schema, every name answered once, no invented numbers.

    python aqev2/aic/validate.py <session> forms|challenges|rebuttals <voice-or-qa>   -> prints issues, exit 1 if any

A figure counts as quoted correctly if it appears in the voice's OWN packet slice (as printed), or is that printed
figure rounded to a whole number or one decimal. Whole numbers 0-10 are free (counts like "3 of 7"). Dates are free.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:  # the check below says so loudly
    jsonschema = None

HERE = Path(__file__).resolve().parent
NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")
DATE = re.compile(r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b|\b(?:Mon|Tue|Wed|Thu|Fri)[a-z]*\s+\d{1,2}\b|\b\d{4}-\d{2}-\d{2}\b")
UNIT = re.compile(r"\b(\d+)[- ]?(?:day|week|session|month|year|bar)s?\b|\b(\d+)\s+of\s+(\d+)\b")


def norm(tok):
    t = tok.replace(",", "").lstrip("-").rstrip(".")
    try:
        x = float(t)
    except ValueError:
        return None
    return x


def harvest(obj, bag):
    if isinstance(obj, dict):
        for v in obj.values():
            harvest(v, bag)
    elif isinstance(obj, list):
        for v in obj:
            harvest(v, bag)
    elif isinstance(obj, bool) or obj is None:
        return
    elif isinstance(obj, (int, float)):
        bag.add(abs(float(obj)))
    elif isinstance(obj, str):
        for m in NUM.findall(DATE.sub(" ", obj)):
            x = norm(m)
            if x is not None:
                bag.add(x)
        for m in NUM.findall(obj):
            x = norm(m)
            if x is not None:
                bag.add(x)


def allowed(bag):
    s = set()
    for x in bag:
        s.add(round(x, 3))
        s.add(float(round(x)))
        s.add(round(x, 1))
        s.add(round(x, 2))
        s.add(float(int(x)))          # truncation, e.g. 4.98 quoted as 4
    return s


def bad_numbers(text, ok, extra=()):
    bad = []
    t = DATE.sub(" ", text or "")
    t = UNIT.sub(" ", t)
    for m in NUM.findall(t):
        x = norm(m)
        if x is None:
            continue
        if x == int(x) and 0 <= x <= 10 and "." not in m:
            continue
        if round(x, 3) in ok or round(x, 3) in extra:
            continue
        bad.append(m)
    return bad


def slice_numbers(session, voice):
    p = HERE / "runs" / session / "slices" / f"{voice}.json"
    bag = set()
    harvest(json.loads(p.read_text(encoding="utf-8")), bag)
    return allowed(bag)


LEGACY = {"PASS": "SKIP"}   # PM, 12 Dec 2026: the stance "pass" is now "skip"; a form written the old way still counts


def upgrade(doc):
    """In place: an older PASS stance, verdict or QA target reads as SKIP."""
    if isinstance(doc, dict):
        for a in doc.get("answers") or []:
            if isinstance(a, dict) and a.get("stance") in LEGACY:
                a["stance"] = LEGACY[a["stance"]]
        for r in doc.get("replies") or []:
            if isinstance(r, dict) and r.get("stance_after") in LEGACY:
                r["stance_after"] = LEGACY[r["stance_after"]]
        for c in doc.get("challenges") or []:
            if isinstance(c, dict) and c.get("target") in LEGACY:
                c["target"] = LEGACY[c["target"]]
    return doc


def schema_issues(doc, name):
    if jsonschema is None:
        return ["jsonschema is not installed: forms cannot be checked (pip install jsonschema)"]
    sch = json.loads((HERE / "contracts" / name).read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(sch)
    return [f"{'/'.join(map(str, e.absolute_path)) or 'form'}: {e.message[:160]}" for e in v.iter_errors(doc)]


def check_form(session, voice, doc, scope):
    upgrade(doc)
    iss = schema_issues(doc, "form.schema.json")
    if iss:
        return iss
    ok = slice_numbers(session, voice)
    if doc["voice"] != voice or doc["session"] != session:
        iss.append("voice or session label does not match this run")
    seen = {}
    for a in doc["answers"]:
        if a["ticker"] in seen:
            iss.append(f"{a['ticker']}: answered twice")
        seen[a["ticker"]] = a
    miss = [t for t in scope if t not in seen]
    extra = [t for t in seen if t not in scope]
    if miss:
        iss.append(f"missing answers for {len(miss)} names: {', '.join(miss)}")
    if extra:
        iss.append(f"answers for names not in scope: {', '.join(extra)}")
    for a in doc["answers"]:
        for k in ("case_for", "case_against", "acts_when", "wrong_if", "cannot_see"):
            b = bad_numbers(a.get(k, ""), ok)
            if b:
                iss.append(f"{a['ticker']} {k}: figure(s) not in your packet: {', '.join(b)}")
    for b in bad_numbers(doc["voice_note"], ok):
        iss.append(f"voice_note: figure not in your packet: {b}")
    return iss


def check_challenges(session, doc, contested):
    upgrade(doc)
    iss = schema_issues(doc, "challenge.schema.json")
    if iss:
        return iss
    ok = slice_numbers(session, "steenbarger")
    ids = set()
    for c in doc["challenges"]:
        if c["id"] in ids:
            iss.append(f"{c['id']}: duplicate id")
        ids.add(c["id"])
        if c["ticker"] not in contested:
            iss.append(f"{c['id']}: {c['ticker']} is not on the contested list")
        b = bad_numbers(c["point"], ok)
        if b:
            iss.append(f"{c['id']}: figure(s) not in the packet: {', '.join(b)}")
    return iss


def check_rebuttal(session, voice, doc, expected):
    """expected: {challenge_id: {"ticker", "stance"}} addressed to this voice (its round-1 stance)."""
    upgrade(doc)
    iss = schema_issues(doc, "rebuttal.schema.json")
    if iss:
        return iss
    ok = slice_numbers(session, voice)
    got = {r["challenge_id"]: r for r in doc["replies"]}
    for cid, e in expected.items():
        t = e["ticker"]
        if cid not in got:
            iss.append(f"{cid} ({t}): not answered")
            continue
        g = got[cid]
        e = {**e, "stance": LEGACY.get(e["stance"], e["stance"])}
        if g["ticker"] != t:
            iss.append(f"{cid}: ticker should be {t}")
        if g["reply"] == "STANDS" and g["stance_after"] != e["stance"]:
            iss.append(f"{cid}: STANDS means stance_after stays {e['stance']}")
        if g["reply"] == "CONCEDE" and g["stance_after"] == e["stance"]:
            iss.append(f"{cid}: CONCEDE means stance_after changes from {e['stance']}")
    for r in doc["replies"]:
        if r["challenge_id"] not in expected:
            iss.append(f"{r['challenge_id']}: was not addressed to you")
        for b in bad_numbers(r["answer"], ok):
            iss.append(f"{r['challenge_id']}: figure not in your packet: {b}")
    return iss


def check_chair(session, doc, packet_numbers, tally_numbers):
    iss = schema_issues(doc, "chair.schema.json")
    if iss:
        return iss
    ok = packet_numbers | tally_numbers
    texts = [("verdict", doc["verdict"]), ("market_context", doc["market_context"]), ("hold_note", doc["hold_note"]),
             ("pass_note", doc["pass_note"]), ("qa_note", doc.get("qa_note", "")), ("what_changes_the_call", doc["what_changes_the_call"])]
    for n in doc["advance_notes"]:
        texts += [(n["ticker"] + " why_agreed", n["why_agreed"]), (n["ticker"] + " dissent", n["dissent"])]
        texts += [(f"{n['ticker']} cio.{k}", v) for k, v in (n.get("cio") or {}).items() if isinstance(v, str)]
    texts += [(f"cio.{k}", v) for k, v in (doc.get("cio") or {}).items() if isinstance(v, str)]
    for k, t in texts:
        b = bad_numbers(t, ok)
        if b:
            iss.append(f"{k}: figure(s) not in the packet or the tally: {', '.join(b)}")
    return iss


def check_cio(doc, adv, facts):
    """The CIO view (PM, 23 Dec 2026): required when a name advances; one rank each, 1 to n; the facts step must have run."""
    if not adv:
        return []
    iss = [] if facts else ["cio_facts.json is missing: run `run.py facts <date>` first"]
    if not doc.get("cio"):
        iss.append("cio is missing: the CIO's call across the names (headline, book, record)")
    ranks = [(n.get("cio") or {}).get("rank") for n in doc["advance_notes"]]
    if sorted(r or 0 for r in ranks) != list(range(1, len(adv) + 1)):
        iss.append(f"every ADVANCE name needs a cio view with its own rank, 1 to {len(adv)}; has {ranks}")
    return iss


def _main():
    session, kind, who = sys.argv[1], sys.argv[2], sys.argv[3]
    run = HERE / "runs" / session
    pk = json.loads((run / "packet.json").read_text(encoding="utf-8"))
    scope = [n["ticker"] for n in pk["names"]]
    if kind == "forms":
        doc = json.loads((run / "forms" / f"{who}.json").read_text(encoding="utf-8"))
        iss = check_form(session, who, doc, scope)
    elif kind == "challenges":
        doc = json.loads((run / "challenges.json").read_text(encoding="utf-8"))
        cont = json.loads((run / "contested.json").read_text(encoding="utf-8"))["tickers"]
        iss = check_challenges(session, doc, cont)
    elif kind == "rebuttals":
        doc = json.loads((run / "rebuttals" / f"{who}.json").read_text(encoding="utf-8"))
        exp = json.loads((run / "rebuttal_asks.json").read_text(encoding="utf-8")).get(who, {})
        iss = check_rebuttal(session, who, doc, exp)
    else:
        raise SystemExit("kind: forms | challenges | rebuttals")
    if iss:
        print(f"{kind}/{who}: {len(iss)} issue(s)")
        for i in iss[:60]:
            print(" -", i)
        sys.exit(1)
    print(f"{kind}/{who}: OK")


if __name__ == "__main__":
    _main()
