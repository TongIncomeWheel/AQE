"""AQEv2 -- the week structure of the Market Brief.

Every build saves a dated snapshot (aqev2/dist/archive/<session>.json): the mechanical brief plus the
trend-and-themes daily (weather checks, leading themes and groups, live setups). The page then reads a week as:

  * Weekly brief .... the snapshot of the previous week's last session (the review written for the week ahead)
  * Daily reads ..... one snapshot per session of the week, Monday to Friday, as each close comes in

Two weeks are bundled into data.json: the current trading week and the one before (for "last week").
On a weekend the current trading week is the coming one.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ARCH = Path(__file__).resolve().parent / "dist" / "archive"
ET = ZoneInfo("America/New_York")
KEEP_DAYS = 70


def desk_daily(data: dict) -> dict:
    """The trend-and-themes half of a daily read, from the same build."""
    w = data.get("weather") or {}
    th = data.get("themes") or {}
    ind = data.get("industry") or {}
    mb = data.get("model_book") or {}
    out = {"status": "OK"}
    if w.get("status") == "OK":
        known = [c for c in w.get("checks") or [] if c.get("pass") is not None]
        out["weather"] = {"stance": w.get("stance"), "headline": w.get("headline"), "regime": w.get("regime"),
                          "passed": sum(1 for c in known if c["pass"]), "known": len(known),
                          "checks": [{"group": c.get("group"), "label": c["label"], "pass": c["pass"]} for c in w.get("checks") or []]}
    if th.get("status") == "OK":
        bs = th.get("baskets") or []
        r1 = lambda b: ((b.get("ret_pct") or {}).get("1d"))
        lead = sorted([b for b in bs if b.get("leading")], key=lambda b: -(b.get("rs_1m") or 0))
        out["themes"] = {
            "summary": th.get("summary"),
            "leading": [{"name": b["display_name"], "rs_1m": b.get("rs_1m"), "thrust": b.get("thrust"), "ret_1d": r1(b),
                         "sector": b.get("sector")} for b in lead[:10]],
            "up_most": [{"name": b["display_name"], "ret_1d": r1(b)} for b in sorted(bs, key=lambda b: -(r1(b) or -99))[:5]],
            "down_most": [{"name": b["display_name"], "ret_1d": r1(b)} for b in sorted(bs, key=lambda b: (r1(b) or 99))[:5]],
            "reclaimed_today": th.get("reclaimed_today"), "lost_today": th.get("lost_today")}
    if ind.get("status") == "OK":
        nm = {g["ticker"]: g["name"] for g in ind.get("groups") or []}
        out["groups"] = {k: [{"ticker": t, "name": nm.get(t, t)} for t in (ind.get(k) or [])[:8]]
                         for k in ("leading", "fresh_surge", "cooling")}
    if mb.get("status") == "OK":
        live = [e for e in mb.get("entries") or [] if e.get("status") in ("TRIGGERED", "READY", "WATCH")]
        out["setups"] = [{k: e.get(k) for k in ("ticker", "setup", "status", "pivot", "stop", "sector", "stage")}
                         for e in live[:20]]
    return out


def _close_diff(old: dict, new: dict):
    """Index closes that differ between two snapshots of the same session."""
    o = {r.get("symbol"): r.get("close") for r in (old.get("scorecard") or {}).get("rows") or []}
    for r in (new.get("scorecard") or {}).get("rows") or []:
        a, b = o.get(r.get("symbol")), r.get("close")
        if a is not None and b is not None and abs(a - b) > 0.005:
            yield r.get("symbol"), a, b


def save(brief: dict, desk_daily: dict | None):
    """Archive this build's snapshot under its session date. A live build replaces a backfilled one; a backfill
    never replaces a live one."""
    if not isinstance(brief, dict) or brief.get("status") != "OK":
        return None
    ARCH.mkdir(parents=True, exist_ok=True)
    f = ARCH / f"{brief['as_of']}.json"
    # A bar dated after the session means live quotes leaked in: refuse to save rather than file them under it.
    late = [r.get("symbol") for r in (brief.get("scorecard") or {}).get("rows") or []
            if (r.get("week_closes") or [[""]])[-1][0] > brief["as_of"]]
    if late:
        print(f"  WARNING: snapshot {brief['as_of']} NOT saved: {', '.join(late)} carry bars after that session")
        return None
    if f.exists():
        try:
            old = json.loads(f.read_text(encoding="utf-8")).get("brief", {})
        except Exception:  # noqa: BLE001
            old = {}
        if brief.get("backfilled") and old and not old.get("backfilled"):
            return f
        # A closed session's live snapshot keeps its closes: a rebuild may refresh it only if the index
        # closes match (to the cent). Different closes mean the new build read something else (live quotes).
        if old and not old.get("backfilled") and not brief.get("backfilled"):
            moved = [f"{s} {a} -> {b}" for s, a, b in _close_diff(old, brief)]
            if moved:
                print(f"  WARNING: snapshot {brief['as_of']} kept: a closed session's closes never change ({'; '.join(moved)})")
                return f
    snap = {"session": brief["as_of"], "saved_at": datetime.now(ET).isoformat(timespec="minutes"),
            "brief": brief, "desk_daily": desk_daily or {"status": "UNAVAILABLE", "reason": "not archived for this session"}}
    f.write_text(json.dumps(snap, separators=(",", ":"), default=str), encoding="utf-8")
    cutoff = date.today() - timedelta(days=KEEP_DAYS)
    for old in ARCH.glob("*.json"):
        try:
            if date.fromisoformat(old.stem) < cutoff:
                old.unlink()
        except ValueError:
            continue
    return f


def _snaps():
    out = {}
    for f in sorted(ARCH.glob("*.json")) if ARCH.exists() else []:
        try:
            out[date.fromisoformat(f.stem)] = f
        except ValueError:
            continue
    return out


def _load(f):
    """A snapshot, with the one Weather reading attached (computed from what the snapshot saved)."""
    from aqev2 import weather_one as WO
    snap = json.loads(f.read_text(encoding="utf-8"))
    w = (snap.get("desk_daily") or {}).get("weather") or {}
    snap["weather_one"] = WO.build(w.get("checks"), (snap.get("brief") or {}).get("confirmation"))
    return snap


def trading_monday(now: datetime | None = None) -> date:
    d = (now or datetime.now(ET)).date()
    if d.weekday() >= 5:  # weekend: the coming week
        d += timedelta(days=7 - d.weekday())
    return d - timedelta(days=d.weekday())


def _week(monday: date, snaps: dict) -> dict:
    friday = monday + timedelta(days=4)
    prior = [d for d in snaps if d < monday]
    anchor = max(prior) if prior else None
    days = [d for d in sorted(snaps) if monday <= d <= friday]
    iso = monday.isocalendar()
    return {"monday": monday.isoformat(), "friday": friday.isoformat(), "iso_week": iso[1],
            "label": f"Week {iso[1]} · {monday.day} {monday.strftime('%b')} – {friday.day} {friday.strftime('%b')} {friday.year}",
            "sessions": [(monday + timedelta(days=i)).isoformat() for i in range(5)],
            "weekly": _load(snaps[anchor]) if anchor else None,
            "days": [_load(snaps[d]) for d in days]}


def view(now: datetime | None = None) -> dict:
    snaps = _snaps()
    m = trading_monday(now)
    return {"status": "OK", "current": _week(m, snaps), "previous": _week(m - timedelta(days=7), snaps),
            "archived_sessions": [d.isoformat() for d in sorted(snaps)]}
