"""THE PAPER BOOK'S MOVES (phase A): what one click on the Cockpit page does to paper.json, as pure functions.

In phase A the pretend broker is the paper book: a "fill" is a record written at the monitor's last 5-minute price. Each function
takes the paper book as it is, returns it as it should be, and refuses (engine.Refuse, ONE plain sentence) when the move must not
happen. The page runs JavaScript mirrors of these (tcPaperEnter, tcPaperTrim, tcPaperMoveStop, tcPaperBreakeven, tcPaperClose),
checked against this file by tests/ui_cockpit.js; the monitor runs check_trade() on every Cockpit trade at its next check, so a
trade the page should not have written is named, loudly, whatever the page did.

Shapes (all optional fields beyond the paper book's own, read by engine.lots_view):
  a lot     {id, ticker, side, shares, entry, stop, initial_stop (the ORIGINAL stop: never changed), stop_shares (what the stop
             covers), initial_shares, stop_source, shares_seen, add_to (an add: not a new trade), cockpit: true, ...}
  a trim    its own CLOSED record {id: <lot>-t<n>, trim_of: <lot id>, shares, entry, exit, ...}: the lot keeps its id and its
             original stop, and the paper book's own marking needs no change
  the log   doc["cockpit_log"]: [{at_iso, kind, ticker, trade_id, text}], newest last, the last LOG_KEEP kept

Order of work in a trim (the guide's rule, kept even on paper): the stop is made smaller FIRST, then the shares are sold, so at no
point does a stop cover more shares than are held.
"""
from __future__ import annotations

import copy
import math

from . import engine as E

LOG_KEEP = 300
FROM = "Cockpit (paper)"


def _open(doc: dict, ticker: str) -> list:
    return [t for t in doc.get("trades") or [] if t.get("status", "open") == "open" and not t.get("trim_of")
            and str(t.get("ticker") or "").upper() == ticker]


def _log(doc: dict, at_iso: str, kind: str, ticker: str, trade_id, text: str) -> None:
    doc["cockpit_log"] = (list(doc.get("cockpit_log") or []) + [{"at_iso": at_iso, "kind": kind, "ticker": ticker, "trade_id": trade_id, "text": text}])[-LOG_KEEP:]


def _px(px, ticker: str, what: str) -> float:
    if px is None:
        raise E.Refuse(f"There is no price for {ticker} at the 5-minute read: {what}.")
    return E.num(px, f"The price of {ticker}")


def enter(doc: dict, t: dict) -> dict:
    """Write one entry the engine has already reviewed (engine.review_entry). t = {id, review_id, ticker, shares, entry, stop,
    stop_source, shares_seen, at_iso, at_words, kind ('market' | 'limit'), price_at_iso, buy_point, size_note}. The lot carries its
    original stop, the stop's source and the share count the PM saw. A second lot in a name already held is an add (same side only):
    its own stop, not a new trade. A review id already in the book is refused: one review, one paper trade."""
    doc = copy.deepcopy(doc)
    doc.setdefault("trades", [])
    tk = str(t.get("ticker") or "").upper()
    sh, en, st = E.num(t.get("shares"), "The share count"), E.num(t.get("entry"), "The entry price"), E.num(t.get("stop"), "The stop price")
    if sh != math.floor(sh):
        raise E.Refuse("The share count must be a whole number.")
    if st >= en:
        raise E.Refuse("The stop is on the wrong side of the price: a long needs its stop under the entry.")
    if t.get("shares_seen") is not None and sh > float(t["shares_seen"]):
        raise E.Refuse("More shares than you saw on the ticket: nothing was written.")
    if t.get("review_id") and any(x.get("review_id") == t["review_id"] for x in doc["trades"]):
        raise E.Refuse("That review was already used: one review writes one paper trade.")
    held = _open(doc, tk)
    if any(E.side_of(x) != "long" for x in held):
        raise E.Refuse(f"{tk} is held short on the paper book: an add must be on the same side.")
    k, n = t["id"], 2
    while any(x.get("id") == k for x in doc["trades"]):
        k, n = f"{t['id']}-{n}", n + 1
    lot = {"id": k, "ticker": tk, "side": "long", "shares": sh, "entry": en, "entered_at": t.get("at_words"), "entered_at_iso": t.get("at_iso"),
           "stop": st, "initial_stop": st, "stop_shares": sh, "initial_shares": sh, "stop_on": "trade", "stop_source": t.get("stop_source"),
           "shares_seen": t.get("shares_seen"), "buy_point": t.get("buy_point"), "target": None, "first_overhead": None, "levels_from": None,
           "size_note": t.get("size_note"), "status": "open", "exit": None, "exit_at": None, "exit_at_iso": None, "exit_reason": None,
           "from": FROM, "cockpit": True, "entry_kind": t.get("kind"), "price_at_iso": t.get("price_at_iso"), "review_id": t.get("review_id"),
           "add_to": held[0]["id"] if held else None}
    if t.get("thread"):                                           # the case it was bought on: money, set-up, committee, trigger
        lot["thread"] = t["thread"]
    doc["trades"].append(lot)
    _log(doc, t.get("at_iso"), "Add" if held else "Buy", tk, k,
         f"{'Added' if held else 'Bought'} on paper: {sh:g} {tk} at {en:.2f}, stop {st:.2f} ({t.get('stop_source') or 'no source given'}).")
    return doc


def trim(doc: dict, ticker: str, pct: float, px, at_iso: str, at_words: str, trim_pcts: list) -> dict:
    """Sell `pct` percent of the shares held now, at the price read. Oldest lot first. The stop is made smaller first."""
    if pct not in trim_pcts:
        raise E.Refuse(f"A trim of {pct:g}% is not one of the buttons.")
    doc = copy.deepcopy(doc)
    lots = _open(doc, ticker)
    if not lots:
        raise E.Refuse(f"There is no open {ticker} paper position to trim.")
    px = _px(px, ticker, "nothing was sold")
    held = sum(float(t["shares"]) for t in lots)
    n = math.floor(held * pct / 100 + 1e-9)
    if n < 1:
        raise E.Refuse(f"{pct:g}% of {held:g} shares is less than one share: nothing to trim.")
    left = n
    for t in lots:
        if left <= 0:
            break
        sh = float(t["shares"])
        k = min(left, sh)
        left -= k
        if t.get("initial_shares") is None:
            t["initial_shares"] = sh
        if t.get("initial_stop") in (None, "") and t.get("stop") not in (None, ""):
            t["initial_stop"] = t["stop"]                         # the original stop goes on the record before anything changes
        if t.get("stop") not in (None, ""):                       # 1. the stop gets smaller first
            t["stop_shares"] = float(t.get("stop_shares") if t.get("stop_shares") is not None else sh) - k
        if k >= sh:                                               # 2. the sell
            t.update({"status": "closed", "exit": px, "exit_at": at_words, "exit_at_iso": at_iso, "exit_reason": f"Trim {pct:g}% (Cockpit)", "stop_shares": None})
            continue
        kk = 1 + sum(1 for x in doc["trades"] if x.get("trim_of") == t["id"])
        doc["trades"].append({**{f: t.get(f) for f in ("ticker", "side", "entry", "entered_at", "entered_at_iso", "initial_stop", "stop_on", "buy_point")},
                              "id": f"{t['id']}-t{kk}", "trim_of": t["id"], "shares": k, "stop": t.get("stop"), "stop_shares": None, "target": None,
                              "first_overhead": None, "status": "closed", "exit": px, "exit_at": at_words, "exit_at_iso": at_iso,
                              "exit_reason": f"Trim {pct:g}% (Cockpit)", "from": FROM, "cockpit": True})
        t["shares"] = sh - k
        if t.get("stop") not in (None, "") and abs(float(t["stop_shares"]) - float(t["shares"])) > 1e-9:
            raise E.Refuse(f"After the trim the {ticker} stop would cover {t['stop_shares']:g} shares with {t['shares']:g} held: nothing was written.")
    _log(doc, at_iso, "Trim", ticker, lots[0]["id"], f"Trimmed {pct:g}% on paper: sold {n:g} {ticker} at {px:.2f}; {held - n:g} left, the stop covers {held - n:g}.")
    return doc


def move_stop(doc: dict, ticker: str, price, px, at_iso: str, why: str = "Stop moved") -> dict:
    """Every lot's stop to one price. Refused on the wrong side of the price (it would fill at once). The original stop stays on the
    record, so R does not change."""
    price = E.num(price, "The stop price")
    doc = copy.deepcopy(doc)
    lots = _open(doc, ticker)
    if not lots:
        raise E.Refuse(f"There is no open {ticker} paper position to move a stop on.")
    px = _px(px, ticker, "the stop was not moved")
    price = E.rnd(price)
    if price >= px:
        raise E.Refuse(f"A stop at {price:.2f} is on the wrong side of the price {px:.2f}: it would fill at once.")
    was = sorted({float(t["stop"]) for t in lots if t.get("stop") not in (None, "")})
    for t in lots:
        if t.get("initial_stop") in (None, "") and t.get("stop") not in (None, ""):
            t["initial_stop"] = t["stop"]
        t.update({"stop": price, "stop_shares": float(t["shares"]), "stop_set_at_iso": at_iso})
    _log(doc, at_iso, "Stop", ticker, lots[0]["id"],
         f"{why} on paper: {ticker} stop {' / '.join(f'{s:.2f}' for s in was) if was else 'none'} to {price:.2f}.")
    return doc


def to_breakeven(doc: dict, ticker: str, px, sched: dict, at_iso: str) -> dict:
    """The stop to the entry plus the fees of both sides (engine.breakeven on the position's average entry)."""
    lots = _open(doc, ticker)
    if not lots:
        raise E.Refuse(f"There is no open {ticker} paper position.")
    sh = sum(float(t["shares"]) for t in lots)
    en = sum(float(t["shares"]) * float(t["entry"]) for t in lots) / sh
    be = E.breakeven("long", en, sh, sched, 0.0)
    if all(t.get("stop") not in (None, "") and float(t["stop"]) >= be - 0.005 for t in lots):
        raise E.Refuse(f"The {ticker} stop is already at or above breakeven ({be:.2f}).")
    return move_stop(doc, ticker, be, px, at_iso, "Stop to breakeven")


def close_all(doc: dict, ticker: str, px, at_iso: str, at_words: str) -> dict:
    """Close every lot at the price read. The position ends flat: on paper a write either happens or it does not."""
    doc = copy.deepcopy(doc)
    lots = _open(doc, ticker)
    if not lots:
        raise E.Refuse(f"There is no open {ticker} paper position to close.")
    px = _px(px, ticker, "nothing was closed")
    held = sum(float(t["shares"]) for t in lots)
    for t in lots:
        if t.get("initial_stop") in (None, "") and t.get("stop") not in (None, ""):
            t["initial_stop"] = t["stop"]
        if t.get("initial_shares") is None:
            t["initial_shares"] = float(t["shares"])
        t.update({"status": "closed", "exit": px, "exit_at": at_words, "exit_at_iso": at_iso, "exit_reason": "Close all (Cockpit)", "stop_shares": None})
    _log(doc, at_iso, "Close", ticker, lots[0]["id"], f"Closed on paper: {held:g} {ticker} at {px:.2f}.")
    return doc


def check_trade(t: dict, one_r, sched: dict) -> str | None:
    """The engine's own read of one open Cockpit lot, at the monitor's next check: None when it stands, else the ONE plain reason it
    should not have been written. The monitor never changes the paper book: the reason is shown, loudly, on the position."""
    tk = t.get("ticker")
    try:
        sh, en = E.num(t.get("shares"), "The share count"), E.num(t.get("entry"), "The entry price")
    except E.Refuse as exc:
        return f"{tk}: {exc}"
    if t.get("stop") in (None, ""):
        return f"{tk} has no stop on the paper book."
    orig = E.original_stop(t)
    if orig is None:
        return f"{tk} has no original stop on file: R cannot be counted."
    long = E.side_of(t) == "long"
    if (orig >= en) if long else (orig <= en):
        return f"{tk}: the original stop {orig:.2f} is on the wrong side of the entry {en:.2f}."
    cover = t.get("stop_shares")
    if cover is not None and abs(float(cover) - sh) > 1e-9:
        return f"{tk}: the stop covers {float(cover):g} shares but {sh:g} are held."
    if t.get("shares_seen") is not None and float(t.get("initial_shares") or sh) > float(t["shares_seen"]) + 1e-9:
        return f"{tk}: {float(t.get('initial_shares') or sh):g} shares were written, more than the {float(t['shares_seen']):g} you saw on the ticket."
    if one_r:
        n0 = float(t.get("initial_shares") or sh)
        loss = E.loss_at_stop(E.side_of(t), n0, en, orig, 0.0, sched)
        if loss > float(one_r) + 0.005:
            return f"{tk}: {n0:g} shares lose ${loss:,.2f} at the original stop, more than your 1R of ${float(one_r):,.2f}."
    return None


def check_book(doc: dict | None, one_r, sched: dict) -> list:
    """Every open Cockpit lot the engine refuses: [{ticker, trade_id, reason}] (empty = every one stands)."""
    out = []
    for t in (doc or {}).get("trades") or []:
        if t.get("cockpit") and t.get("status", "open") == "open" and not t.get("trim_of"):
            why = check_trade(t, one_r, sched)
            if why:
                out.append({"ticker": t.get("ticker"), "trade_id": t.get("id"), "reason": why})
    return out
