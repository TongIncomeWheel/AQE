"""THE BROKER, as the Cockpit sees one: one small interface, and ONE implementation: the pretend broker.

Phase A (PM, 21 Dec 2026) has no broker connection of any kind. PretendBroker keeps its whole state in the paper book's shape
(triggers/paper.py: {version, trades: [...]}), so what the Cockpit does on it is what the desk's paper book would hold. A real
adapter (phase B, only on the PM's word) would implement the same seven calls; nothing else in the package talks to a broker.

The paper book's shape, with the fields the Cockpit adds (all optional; paper.py and the page's paper marks ignore them):
  side "long" | "short"      absent = long
  initial_stop               the ORIGINAL stop: R is always counted from it, whatever the stop is moved to later
  stop_shares                the shares the working stop covers (None = no stop is working)
  initial_shares             the shares the lot was opened with (a trim lowers `shares`, never this)
  trim_of                    on a CLOSED record: the lot this trim was sold from (a trim is its own closed record, so the paper
                             book's closed P&L counts it with no change to paper.py)
  add_to                     the first lot of the position this lot was added to (an add is not a new trade)
  stop_source, shares_seen   which candle the stop came from, and the share count the PM saw when he clicked

The pretend broker is deliberately a little dumb, like a real one: a stop bigger than the position will flip a long into a short
if it fills, and a bracket's stop keeps the full size when only part of the entry fills. Keeping those right is the order
flow's job (orders.py), and the tests prove it does.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Protocol
from zoneinfo import ZoneInfo

SGT = ZoneInfo("Asia/Singapore")


class BrokerDown(Exception):
    """The connection is lost: nothing can be read or sent."""


class Broker(Protocol):
    """The seven calls the Cockpit makes. positions() returns None while the position list has not loaded: "I cannot see the
    position" is never "the position is gone"."""
    def positions(self) -> list | None: ...
    def orders(self) -> list: ...
    def place_bracket(self, ticker: str, side: str, qty: int, kind: str, limit: float | None, stop_price: float, ref: str, meta: dict | None = None) -> dict: ...
    def place_order(self, ticker: str, action: str, qty: int, kind: str, limit: float | None = None, ref: str | None = None, reason: str | None = None) -> dict: ...
    def amend(self, order_id: str, qty: int | None = None, price: float | None = None) -> dict: ...
    def cancel(self, order_id: str) -> dict: ...
    def fills(self, since: int = 0) -> list: ...


class PretendBroker:
    """A broker that exists only in memory, with its book in the paper book's shape. Test knobs: `plan` (what the next entries and
    sells do: "fill", "none" or ("partial", n)), `connected`, `positions_loaded`, `read_only`, `after_cancel` (a hook run after a
    cancel is confirmed: the place to make a stop fill "in the meantime"), stop_fill() and set_quote()."""

    def __init__(self, doc: dict | None = None, now=None):
        self.doc = copy.deepcopy(doc) if doc else {"version": 1, "trades": []}
        self.doc.setdefault("trades", [])
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._orders: dict = {}
        self._fills: list = []
        self._seq = 0
        self.quotes: dict = {}
        self.plan: list = []
        self.sent: list = []          # every order ever sent, in order (tests count them)
        self.log: list = []           # every call that changed something
        self.connected = True
        self.positions_loaded = True
        self.read_only = False
        self.account = "PRETEND-PAPER"
        self.borrowable = True
        self.after_cancel = None
        self.cancel_too_late: set = set()   # lot refs whose stop FILLS when a cancel reaches it (the stop filled "in the meantime")
        for t in self.doc["trades"]:   # a restart: the stops on file are working again, the same size
            if t.get("status", "open") == "open" and t.get("stop") is not None and (t.get("stop_shares") is None or t["stop_shares"] > 0):
                self._new_order(t["ticker"], "SELL" if self._side(t) == "long" else "BUY", int(t.get("stop_shares") or t["shares"]), "STP", float(t["stop"]),
                                ref=t["id"], status="working", note="restored")

    # ---- helpers
    @staticmethod
    def _side(t: dict) -> str:
        return "short" if t.get("side") == "short" else "long"

    def _up(self) -> None:
        if not self.connected:
            raise BrokerDown("the pretend broker's connection is down")

    def _stamp(self) -> tuple[str, str]:
        n = self._now()
        return n.astimezone(SGT).strftime("%a %d %b %H:%M SGT"), n.astimezone(SGT).isoformat(timespec="seconds")

    def _new_order(self, ticker, action, qty, kind, price, ref=None, parent=None, status="working", note=None, reason=None) -> dict:
        self._seq += 1
        o = {"id": f"o{self._seq}", "ticker": ticker, "action": action, "qty": int(qty), "type": kind, "price": price, "ref": ref, "parent": parent,
             "status": status, "filled": 0, "note": note, "reason": reason}
        self._orders[o["id"]] = o
        if note != "restored":
            self.sent.append(copy.deepcopy(o))
        return o

    def _lots(self, ticker: str | None = None) -> list:
        return [t for t in self.doc["trades"] if t.get("status", "open") == "open" and (ticker is None or t["ticker"] == ticker)]

    def _lot(self, ref: str):
        return next((t for t in self.doc["trades"] if t.get("id") == ref), None)

    def _stop_of(self, ref: str):
        return next((o for o in self._orders.values() if o["ref"] == ref and o["type"] == "STP" and o["status"] in ("working", "held")), None)

    def _sync(self) -> None:
        """The book follows the orders: each open lot's `stop` and `stop_shares` are its working stop's price and size."""
        for t in self._lots():
            o = self._stop_of(t["id"])
            t["stop"], t["stop_shares"] = (o["price"], o["qty"]) if o and o["status"] == "working" else (None, None)

    def _px(self, o: dict) -> float:
        if o["type"] in ("LMT", "STP") and o["price"] is not None:
            return float(o["price"])
        q = self.quotes.get(o["ticker"]) or {}
        v = q.get("ask") if o["action"] == "BUY" else q.get("bid")
        return float(v if v is not None else q.get("last"))

    def _plan_next(self):
        return self.plan.pop(0) if self.plan else "fill"

    # ---- test knobs
    def set_quote(self, ticker: str, bid=None, ask=None, last=None, at: float | None = None, live: bool = True) -> None:
        self.quotes[ticker] = {"bid": bid, "ask": ask, "last": last if last is not None else ((bid + ask) / 2 if bid and ask else bid or ask),
                               "at": at if at is not None else self._now().timestamp(), "live": live}

    def stop_fill(self, ref: str) -> dict | None:
        """The lot's working stop fills now, at its price, for its WHOLE size (bigger than the lot = the position flips)."""
        o = self._stop_of(ref)
        if not o or o["status"] != "working":
            return None
        self._fill(o, o["qty"], float(o["price"]))
        return o

    # ---- fills change the book
    def _fill(self, o: dict, n: int, px: float) -> None:
        if n <= 0:
            return
        o["filled"] += n
        o["status"] = "filled" if o["filled"] >= o["qty"] else "working"
        words, iso = self._stamp()
        self._fills.append({"n": len(self._fills) + 1, "order": o["id"], "ticker": o["ticker"], "action": o["action"], "qty": n, "price": px, "ref": o["ref"], "at_iso": iso})
        opening = o.get("opens")
        if opening:
            lot = self._lot(o["ref"])
            if lot is None:
                m = o.get("meta") or {}
                lot = {"id": o["ref"], "ticker": o["ticker"], "side": opening, "shares": 0, "initial_shares": 0, "entry": px, "entered_at": words, "entered_at_iso": iso,
                       "stop": None, "stop_shares": None, "initial_stop": m.get("original_stop"), "stop_on": "trade", "stop_source": m.get("stop_source"),
                       "shares_seen": m.get("shares_seen"), "buy_point": m.get("buy_point"), "target": None, "first_overhead": None, "add_to": m.get("add_to"),
                       "size_note": m.get("size_note"), "status": "open", "exit": None, "exit_at": None, "exit_at_iso": None, "exit_reason": None,
                       "from": m.get("from") or "Cockpit (pretend broker)", "cockpit": True}
                self.doc["trades"].append(lot)
            lot["entry"] = (lot["entry"] * lot["shares"] + px * n) / (lot["shares"] + n)
            lot["shares"] += n
            lot["initial_shares"] += n
            for c in self._orders.values():   # the bracket's stop wakes with the first fill, at the size it was sent with
                if c["parent"] == o["id"] and c["status"] == "held":
                    c["status"] = "working"
        else:
            self._reduce(o, n, px, words, iso)
        self._sync()

    def _reduce(self, o: dict, n: int, px: float, words: str, iso: str) -> None:
        closes = "long" if o["action"] == "SELL" else "short"
        lots = [t for t in self._lots(o["ticker"]) if self._side(t) == closes]
        if o["ref"]:
            lots.sort(key=lambda t: t["id"] != o["ref"])   # the order's own lot first
        left = n
        for t in lots:
            if left <= 0:
                break
            k = min(left, int(t["shares"]))
            left -= k
            why = o.get("reason") or ("Stop hit" if o["type"] == "STP" else "Sold")
            if k >= t["shares"]:
                t.update({"status": "closed", "exit": px, "exit_at": words, "exit_at_iso": iso, "exit_reason": why})   # (a stop left over on it stays working, as at a real broker)
            else:
                kk = 1 + sum(1 for x in self.doc["trades"] if x.get("trim_of") == t["id"])
                self.doc["trades"].append({**{f: t.get(f) for f in ("ticker", "side", "entry", "entered_at", "entered_at_iso", "initial_stop", "stop_on", "buy_point", "from", "cockpit")},
                                           "id": f"{t['id']}-t{kk}", "trim_of": t["id"], "shares": k, "stop": t.get("stop"), "stop_shares": None, "target": None,
                                           "first_overhead": None, "status": "closed", "exit": px, "exit_at": words, "exit_at_iso": iso, "exit_reason": why})
                t["shares"] -= k
        if left > 0:   # sold more than was held: the position has flipped (the hazard an oversized stop creates)
            flip = "short" if closes == "long" else "long"
            self.doc["trades"].append({"id": f"flip-{o['id']}", "ticker": o["ticker"], "side": flip, "shares": left, "initial_shares": left, "entry": px, "entered_at": words,
                                       "entered_at_iso": iso, "stop": None, "stop_shares": None, "initial_stop": None, "stop_on": "trade", "status": "open", "exit": None,
                                       "exit_at": None, "exit_at_iso": None, "exit_reason": None, "from": "an order bigger than the position", "cockpit": False})

    def _try(self, o: dict) -> None:
        """What happens to an entry or a sell when it is sent or changed: the next step of `plan`."""
        p = self._plan_next()
        left = o["qty"] - o["filled"]
        if p == "fill":
            self._fill(o, left, self._px(o))
        elif isinstance(p, (tuple, list)) and p[0] == "partial":
            self._fill(o, min(left, int(p[1])), self._px(o))

    # ---- the interface
    def positions(self) -> list | None:
        self._up()
        if not self.positions_loaded:
            return None
        out: dict = {}
        for t in self._lots():
            p = out.setdefault(t["ticker"], {"ticker": t["ticker"], "shares": 0, "cost": 0.0})
            s = 1 if self._side(t) == "long" else -1
            p["shares"] += s * int(t["shares"])
            p["cost"] += s * int(t["shares"]) * float(t["entry"])
        return [{"ticker": k, "side": "long" if p["shares"] > 0 else "short", "shares": abs(p["shares"]), "entry": abs(p["cost"] / p["shares"])} for k, p in sorted(out.items()) if p["shares"]]

    def orders(self) -> list:
        self._up()
        return [copy.deepcopy(o) for o in self._orders.values() if o["status"] in ("working", "held")]

    def order(self, order_id: str) -> dict:
        return copy.deepcopy(self._orders[order_id])

    def quote(self, ticker: str) -> dict | None:
        """The pretend price feed (a real build reads prices from its own feed, not from the broker)."""
        return self.quotes.get(ticker)

    def place_bracket(self, ticker, side, qty, kind, limit, stop_price, ref, meta=None) -> dict:
        """The entry and its stop go in TOGETHER: the stop is the entry's child, the same size, and wakes with the entry's first fill."""
        self._up()
        if self.read_only:
            raise BrokerDown("the pretend broker is read-only")
        long = side == "long"
        e = self._new_order(ticker, "BUY" if long else "SELL", qty, "MKT" if kind == "market" else "LMT", limit, ref=ref)
        e["opens"], e["meta"] = side, dict(meta or {})
        s = self._new_order(ticker, "SELL" if long else "BUY", qty, "STP", float(stop_price), ref=ref, parent=e["id"], status="held")
        self.log.append(("bracket", ticker, side, qty, stop_price))
        self._try(e)
        return {"entry": self.order(e["id"]), "stop": self.order(s["id"])}

    def place_order(self, ticker, action, qty, kind, limit=None, ref=None, reason=None) -> dict:
        self._up()
        if self.read_only:
            raise BrokerDown("the pretend broker is read-only")
        o = self._new_order(ticker, action, qty, {"market": "MKT", "limit": "LMT", "stop": "STP"}[kind], limit, ref=ref, reason=reason)
        self.log.append(("order", ticker, action, qty, kind, limit))
        if kind != "stop":
            self._try(o)
        self._sync()
        return self.order(o["id"])

    def amend(self, order_id, qty=None, price=None) -> dict:
        self._up()
        o = self._orders[order_id]
        if o["status"] not in ("working", "held"):
            raise ValueError(f"order {order_id} is {o['status']}: it cannot be changed")
        if qty is not None:
            o["qty"] = int(qty)
        if price is not None:
            o["price"] = float(price)
        self.log.append(("amend", o["ticker"], order_id, qty, price))
        if o["type"] != "STP":
            self._try(o)
        self._sync()
        return self.order(order_id)

    def cancel(self, order_id) -> dict:
        self._up()
        o = self._orders[order_id]
        if o["type"] == "STP" and o["status"] == "working" and o["ref"] in self.cancel_too_late:
            self.cancel_too_late.discard(o["ref"])
            self._fill(o, o["qty"], float(o["price"]))      # too late: it had already filled
        if o["status"] in ("working", "held"):
            o["status"] = "cancelled"
            for c in self._orders.values():   # an entry that never filled takes its sleeping stop with it
                if c["parent"] == order_id and c["status"] == "held":
                    c["status"] = "cancelled"
        self.log.append(("cancel", o["ticker"], order_id))
        self._sync()
        if self.after_cancel:
            hook, self.after_cancel = self.after_cancel, None
            hook(o)
        return copy.deepcopy(o)

    def fills(self, since: int = 0) -> list:
        self._up()
        return [dict(f) for f in self._fills if f["n"] > since]

    # ---- the book, in the paper book's shape
    def paper_doc(self) -> dict:
        self._sync()
        return copy.deepcopy(self.doc)
