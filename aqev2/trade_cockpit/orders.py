"""THE ORDER FLOW of the AQEv2 Cockpit: the entry with its stop, managing a position, and the watchdog, on any Broker
(broker.py). In phase A the only broker is the pretend one. Every rule it applies is the engine's (engine.py).

  Cockpit.review(ticket)   the numbers the PM looks at: shares, stop, loss, position size. Sends nothing.
  Cockpit.enter(review)    the PM's click: the engine works everything out again from fresh prices and compares it with what he
                           saw; the trade is saved to disk with its ORIGINAL stop BEFORE anything is sent; the entry and its stop
                           go in together. One review sends at most one order, once.
  trim / stop_to_breakeven / move_stop / close_all     the manage buttons. A stop is never bigger than the position.
  watchdog()               one pass (run it every second): it only makes things smaller or safer and never opens a trade.

ORDERS ALWAYS START SWITCHED OFF, at every start and after every reconnect. Nothing in this file switches them on: only
set_orders(True), which is the PM's click, does. AQE makes no decision and sets no size beyond arithmetic on the PM's own 1R.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

from . import engine as E
from .broker import BrokerDown


class Cockpit:
    def __init__(self, broker, cfg: dict, one_r: float, clock, prices, stop_feed=None, state_path=None, account: float | None = None,
                 holidays=None, early=None):
        E.check_config(cfg)
        self.b, self.cfg, self.clock, self.prices, self.stop_feed = broker, cfg, clock, prices, stop_feed
        self.one_r, self.account = float(E.num(one_r, "The 1R")), account
        self.sched = E.schedule(cfg)
        self.holidays, self.early = holidays, early
        self.state_path = Path(state_path) if state_path else None
        self.state = {"trades": {}, "fill_n": 0, "seq": 0}
        if self.state_path and self.state_path.exists():
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))   # a restart: the original stops are still here
        self.orders_on = False                    # every start begins with orders off
        self.account_id = getattr(broker, "account", None)
        self.prices_old = False
        self.risk_lock = None                     # "normal" | "reduced": the PM's own choice
        self.curve = None                         # the closed-trade R list the risk was last read from
        self.alarms: list = []
        self.alerts: list = []
        self._reviews: dict = {}                  # review id -> issued at (each works once)
        self._last_sent: dict = {}                # ticker -> epoch seconds of the last entry sent
        self._no_stop_since: dict = {}
        self._flat_seen: set = set()
        self._curve_closed = None                 # how many trades had closed when the curve was last read

    # ---------------------------------------------------------------- state
    def _save(self) -> None:
        if not self.state_path:
            return
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def _now(self) -> float:
        return self.clock.now().timestamp()

    def set_orders(self, on: bool) -> None:
        """The PM's switch. This is the ONLY way orders come on."""
        self.orders_on = bool(on)

    def reconnect(self) -> None:
        """Every reconnect begins with orders off, whatever they were."""
        self.orders_on = False
        if hasattr(self.b, "connected"):
            self.b.connected = True
        self.prices_old = False

    def _ingest(self) -> None:
        """Bring the trade records up to date from the broker's fills (each fill once)."""
        changed = False
        for f in self.b.fills(self.state["fill_n"]):
            self.state["fill_n"] = f["n"]
            changed = True
            rec = self.state["trades"].get(f["ref"]) if f.get("ref") else None
            if rec and f["action"] == ("BUY" if rec["side"] == "long" else "SELL"):
                tot = rec["shares"] + f["qty"]
                rec["entry"] = (rec["entry"] * rec["shares"] + f["price"] * f["qty"]) / tot if rec["shares"] else f["price"]
                rec["shares"], rec["initial_shares"] = tot, rec["initial_shares"] + f["qty"]
                continue
            left = f["qty"]
            lots = [r for r in self.state["trades"].values() if r["ticker"] == f["ticker"] and r["shares"] > 0 and f["action"] == ("SELL" if r["side"] == "long" else "BUY")]
            lots.sort(key=lambda r: (r["ref"] != f.get("ref"), r["n"]))
            for r in lots:
                k = min(left, r["shares"])
                r["shares"] -= k
                r["realised"] = r.get("realised", 0.0) + (1 if r["side"] == "long" else -1) * (f["price"] - r["entry"]) * k
                left -= k
                if left <= 0:
                    break
        if changed:
            self._save()

    def _ord(self, oid: str) -> dict:
        """An order's state from the two calls every broker has: working if it is still listed, and how much of it has filled."""
        working = any(o["id"] == oid for o in self.b.orders())
        filled = sum(f["qty"] for f in self.b.fills(0) if f["order"] == oid)
        return {"status": "working" if working else ("filled" if filled else "cancelled"), "filled": filled}

    def lots(self, ticker: str | None = None) -> list:
        return sorted((r for r in self.state["trades"].values() if r["shares"] > 0 and (ticker is None or r["ticker"] == ticker)), key=lambda r: r["n"])

    def _stops(self, ticker: str) -> dict:
        """The working stops on a ticker, by lot ref (a stop with no ref of ours is under the key None, as a list)."""
        out: dict = {None: []}
        for o in self.b.orders():
            if o["ticker"] == ticker and o["type"] == "STP" and o["status"] == "working":
                if o.get("ref") in self.state["trades"]:
                    out[o["ref"]] = o
                else:
                    out[None].append(o)
        return out

    def risk(self) -> dict:
        return E.risk_mode(self.curve or [], self.one_r, self.cfg["risk"], self.risk_lock)

    def refresh_curve(self, closed_r: list) -> None:
        """Read the closed-trade R again (the risk that follows results). closed_r = one R per closed trade, oldest first."""
        self.curve = list(closed_r)
        self._curve_closed = self._closed_count()

    def _closed_count(self) -> int:
        return sum(1 for r in self.state["trades"].values() if r["shares"] == 0 and r["initial_shares"] > 0)

    def position(self, ticker: str, px: float | None = None) -> dict | None:
        """One position's row, R counted from the stored ORIGINAL stops (engine.position_row)."""
        self._ingest()
        ls = self.lots(ticker)
        if not ls:
            return None
        st = self._stops(ticker)
        lots = [{"id": r["ref"], "side": r["side"], "shares": r["shares"], "initial_shares": r["initial_shares"], "entry": r["entry"], "initial_stop": r["original_stop"],
                 "stop": (st.get(r["ref"]) or {}).get("price"), "stop_shares": (st.get(r["ref"]) or {}).get("qty", 0)} for r in ls]
        return E.position_row(ticker, lots, px, {"account": self.account, "one_r": self.one_r, "sched": self.sched})

    # ---------------------------------------------------------------- the entry
    def _session(self) -> dict:
        return E.session_at(self.clock.now(), self.holidays, self.early)

    def _fresh(self, t: dict, ses: dict) -> dict:
        """The ticket's numbers worked out now: the entry price, the stop, the size. Raises Refuse with the one reason."""
        side, kind, long = t["side"], t.get("kind", "market"), t["side"] == "long"
        q = self.prices(t["ticker"]) or {}
        bid, ask = q.get("bid"), q.get("ask")
        if not q.get("live", True):
            raise E.Refuse("Prices are delayed: nothing is sent on a delayed price.")
        if not bid or not ask or bid <= 0 or ask <= 0 or ask < bid:
            raise E.Refuse(f"There is no clean bid and ask for {t['ticker']}.")
        px = ask if long else bid
        if kind == "limit":
            entry = E.num(t.get("limit"), "The limit price")
            why = E.typed_price_ok("limit", entry, px, self.cfg)
            if why:
                raise E.Refuse(why)
        elif kind == "stop":
            entry = E.num(t.get("limit"), "The trigger price")
            why = E.typed_price_ok("stop", entry, px, self.cfg)
            if why:
                raise E.Refuse(why)
        elif ses["session"] != "regular":   # outside regular hours "market" is a limit a little through the quote, sized at that worst price
            thru = self.cfg["entry"]["extended_limit_through_pct"] / 100
            entry = E.rnd(px * (1 + thru) if long else px * (1 - thru))
        else:
            entry = px
        stop = t.get("stop")
        if self.stop_feed and t.get("stop_key") and t["stop_key"] != "typed":
            stop = self.stop_feed(t["ticker"], side, t["stop_key"])
        if stop is None:
            raise E.Refuse("There is no stop level for this choice right now.")
        stop = E.num(stop, "The stop price")
        if (px <= stop) if long else (px >= stop):
            raise E.Refuse(f"The price {px:.2f} is already through the stop {stop:.2f}.")
        rk = self.risk()
        mx = self.cfg["risk"].get("max_r")
        sz = E.size(side, entry, stop, budget=rk["budget"], account=self.account, spread=max(0.0, ask - bid), sched=self.sched,
                    max_budget=self.one_r * mx if mx is not None else None)
        return {"entry": entry, "stop": stop, "size": sz, "price_at": q.get("at"), "kind": kind, "risk": rk, "quote": px}

    def review(self, ticket: dict) -> dict:
        """What the PM looks at before he clicks. Sends nothing; valid once, for a few seconds."""
        ses = self._session()
        out = {"ticker": ticket["ticker"], "side": ticket["side"], "kind": ticket.get("kind", "market"), "stop_key": ticket.get("stop_key"),
               "limit": ticket.get("limit"), "session": ses["session"], "ok": False, "reason": None, "warn": []}
        try:
            if self.curve is None or self._curve_closed != self._closed_count():
                raise E.Refuse("A trade has closed since the risk was last read: refresh the closed-trade curve before sizing.")
            f = self._fresh(ticket, ses)
        except E.Refuse as exc:
            out["reason"] = str(exc)
            return out
        except BrokerDown:
            out["reason"] = "Not connected: nothing can be sized or sent."
            return out
        sz = f["size"]
        self.state["seq"] += 1
        rid = f"rv{self.state['seq']}"
        self._reviews[rid] = self._now()
        out.update({"id": rid, "ok": sz["ok"], "reason": sz["reason"], "entry": f["entry"], "stop": f["stop"], "shares": sz["shares"], "loss": sz.get("loss"),
                    "position_usd": sz.get("position_usd"), "position_pct": sz.get("position_pct"), "budget": sz.get("budget"), "risk_mode": f["risk"]["mode"],
                    "at": self._now(), "planning_only": not ses["orders"]})
        kr = E.entry_kind_allowed(ses, out["kind"] if ses["session"] == "regular" or out["kind"] != "market" else "limit")
        if kr:
            out["warn"].append(kr)
        if ses["session"] in ("premarket", "after"):
            out["warn"].append("The attached stop sleeps until the 09:30 New York open: outside regular hours nothing sells for you.")
        return out

    def _blocks(self, seen: dict, ses: dict) -> str | None:
        """Every hard block that is not a number comparison. The first one that applies, as one plain sentence."""
        tk = seen["ticker"]
        if getattr(self.b, "connected", True) is False:
            return "Not connected: nothing was sent."
        if getattr(self.b, "account", None) != self.account_id:
            return "The account changed since the cockpit started: nothing was sent."
        if getattr(self.b, "read_only", False):
            return "The broker link is read-only: nothing was sent."
        if not ses.get("calendar_ok", True):
            return ses["reason"]
        if seen.get("side") == "short" and not getattr(self.b, "borrowable", True):
            return f"There are too few {tk} shares to borrow for a short."
        now = self._now()
        if tk in self._last_sent and now - self._last_sent[tk] < self.cfg["entry"]["double_click_seconds"]:
            return f"{tk} was sent a moment ago: this click was ignored."
        for o in self.b.orders():
            if o["ticker"] != tk:
                continue
            if o["type"] != "STP" or o.get("ref") not in self.state["trades"]:
                return f"{tk} already has a working entry or an order the cockpit does not know: nothing was sent."
        pos = self.b.positions()
        if pos is None:
            return "The position list has not loaded yet: nothing was sent."
        for p in pos:
            if p["ticker"] == tk and p["side"] != seen["side"]:
                return f"You hold the other side of {tk}: use Manage to get out first."
        if self.curve is None or self._curve_closed != self._closed_count():
            return "A trade has closed since the risk was last read: refresh the closed-trade curve first."
        return None

    def enter(self, seen: dict) -> dict:
        """The PM's click on Buy or Short, with the numbers he was looking at. -> {ok, reason, shares, ref, entry, stop}.
        Whatever the page asks for, nothing goes out with orders off, on a used or expired review, or when a fresh number disagrees."""
        out = {"ok": False, "reason": None, "shares": 0, "ref": None}
        rid = seen.get("id")
        issued = self._reviews.pop(rid, None) if rid else None    # each review works ONCE: it is spent the moment it is clicked
        if not self.orders_on:
            out["reason"] = "Orders are switched off: nothing was sent."
            return out
        if issued is None:
            out["reason"] = "That review was already used or is not known: look at the ticket again."
            return out
        try:
            ses = self._session()
            block = self._blocks(seen, ses)
            kind = seen.get("kind", "market")
            fr = {"orders_on": self.orders_on, "block": block, "session": ses["session"], "now": self._now(),
                  "kind_reason": E.entry_kind_allowed(ses, "limit" if (kind == "market" and ses["session"] in ("premarket", "after")) else kind)}
            f = None
            if not block:
                try:
                    f = self._fresh(seen, ses)
                except E.Refuse as exc:
                    fr["block"] = str(exc)
            if f:
                fr.update({"entry": f["entry"], "stop": f["stop"], "shares": f["size"]["shares"], "size_reason": f["size"]["reason"], "price_at": f["price_at"]})
            res = E.review_entry({**seen, "at": issued}, fr, self.cfg)
        except BrokerDown:
            res = {"ok": False, "reason": "Not connected: nothing was sent.", "shares": 0}
        if not res["ok"]:
            out["reason"] = res["reason"]
            return out
        long = seen["side"] == "long"
        self.state["seq"] += 1
        ref = f"ck-{seen['ticker']}-{self.state['seq']}"
        first = next((r["ref"] for r in self.lots(seen["ticker"])), None)
        self.state["trades"][ref] = {"ref": ref, "n": self.state["seq"], "ticker": seen["ticker"], "side": seen["side"], "original_stop": f["stop"], "stop_price": f["stop"],
                                     "stop_source": seen.get("stop_source") or seen.get("stop_key"), "shares_seen": seen.get("shares"), "shares": 0, "initial_shares": 0,
                                     "entry": 0.0, "add_to": first, "saved_at": self.clock.now().isoformat(timespec="seconds")}
        self._save()                                             # on disk BEFORE it is sent: a crash cannot lose the original stop
        self._last_sent[seen["ticker"]] = self._now()
        extended = ses["session"] in ("premarket", "after")
        kind_out = "limit" if (extended and seen.get("kind", "market") == "market") else seen.get("kind", "market")
        br = self.b.place_bracket(seen["ticker"], seen["side"], res["shares"], kind_out, f["entry"] if kind_out != "market" else None, f["stop"], ref,
                                  {"original_stop": f["stop"], "stop_source": seen.get("stop_source") or seen.get("stop_key"), "shares_seen": seen.get("shares"), "add_to": first})
        eid = br["entry"]["id"]
        if br["entry"]["status"] != "filled" and (extended or kind_out == "market"):
            # outside regular hours (and for a market order that somehow did not fill): what has not filled in a few seconds is cancelled
            self.clock.sleep(self.cfg["entry"]["extended_cancel_seconds"] if extended else self.cfg["manage"]["fill_settle_seconds"])
            if self._ord(eid)["status"] == "working":
                self.b.cancel(eid)
        self._ingest()
        self.fit_stops(seen["ticker"])                           # a part fill leaves a stop of the filled size, never the size asked for
        rec = self.state["trades"][ref]
        if rec["shares"] == 0 and self._ord(eid)["status"] != "working":
            del self.state["trades"][ref]
            self._save()
        out.update({"ok": True, "shares": rec["shares"], "asked": res["shares"], "ref": ref, "entry": f["entry"], "stop": f["stop"],
                    "working": self._ord(eid)["status"] == "working"})
        return out

    # ---------------------------------------------------------------- managing
    def _guard(self) -> None:
        if not self.orders_on:
            raise E.Refuse("Orders are switched off: nothing was sent.")
        if getattr(self.b, "connected", True) is False:
            raise E.Refuse("Not connected: nothing was sent.")

    def fit_stops(self, ticker: str) -> None:
        """THE RULE: a stop is never bigger than the position. Each lot's stop is made the size of the shares the lot holds now; a lot
        that holds shares and has lost its stop gets it back at its last price; a lot with no shares left has its stop cancelled
        (the fills say the shares are gone, so this is not a guess)."""
        self._ingest()
        st = self._stops(ticker)
        for r in [x for x in self.state["trades"].values() if x["ticker"] == ticker]:
            o = st.get(r["ref"])
            if r["shares"] > 0 and o and o["qty"] != r["shares"]:
                self.b.amend(o["id"], qty=r["shares"])
            elif r["shares"] > 0 and not o and r.get("stop_price") is not None and not any(x.get("ref") == r["ref"] and x["status"] == "held" for x in self.b.orders()):
                self.b.place_order(ticker, "SELL" if r["side"] == "long" else "BUY", r["shares"], "stop", r["stop_price"], ref=r["ref"])
            elif r["shares"] == 0 and o:
                self.b.cancel(o["id"])

    def trim(self, ticker: str, pct: float) -> dict:
        """Sell `pct` percent of the shares held NOW. Order of work: the stop is made smaller FIRST, then the sell goes; if the sell
        does not fill, the stop is made to cover every share again."""
        self._guard()
        if pct not in self.cfg["manage"]["trim_pcts"]:
            raise E.Refuse(f"A trim of {pct:g}% is not one of the buttons.")
        self._ingest()
        lots = self.lots(ticker)
        held = sum(r["shares"] for r in lots)
        n = math.floor(held * pct / 100 + 1e-9)
        if n < 1:
            raise E.Refuse(f"{pct:g}% of {held} shares is less than one share: nothing to trim.")
        q = self.prices(ticker) or {}
        regular = self._session()["session"] == "regular"
        left, sold = n, 0
        for r in lots:
            if left <= 0:
                break
            k = min(left, r["shares"])
            left -= k
            o = self._stops(ticker).get(r["ref"])
            if o:                                                 # 1. the stop gets smaller first
                if o["qty"] - k > 0:
                    self.b.amend(o["id"], qty=o["qty"] - k)
                else:
                    self.b.cancel(o["id"])
            act = "SELL" if r["side"] == "long" else "BUY"
            if regular:                                           # 2. the sell
                s = self.b.place_order(ticker, act, k, "market", ref=r["ref"], reason=f"Trim {pct:g}%")
            else:
                thru = self.cfg["entry"]["extended_limit_through_pct"] / 100
                lim = E.rnd(q["bid"] * (1 - thru)) if act == "SELL" else E.rnd(q["ask"] * (1 + thru))
                s = self.b.place_order(ticker, act, k, "limit", lim, ref=r["ref"], reason=f"Trim {pct:g}%")
            if s["status"] != "filled":
                self.clock.sleep(self.cfg["manage"]["fill_settle_seconds"])
                if self._ord(s["id"])["status"] == "working":
                    self.b.cancel(s["id"])
            got = self._ord(s["id"])["filled"]
            sold += got
            if got > 0:
                r["trimmed"] = True
        self.fit_stops(ticker)                                    # 3. whatever filled, the stop now covers exactly the shares held
        self._save()
        return {"ok": sold > 0, "asked": n, "sold": sold, "shares": sum(r["shares"] for r in self.lots(ticker)),
                "reason": None if sold == n else ("The sell did not fill: the stop covers every share again." if sold == 0 else f"Only {sold} of {n} filled: the stop covers the {sum(r['shares'] for r in self.lots(ticker))} shares left.")}

    def move_stop(self, ticker: str, price) -> dict:
        """Move every lot's stop to a typed price. Refused on the wrong side of the price (it would fill at once). R does not change:
        it is counted from the original stop."""
        self._guard()
        price = E.num(price, "The stop price")
        self._ingest()
        lots = self.lots(ticker)
        if not lots:
            raise E.Refuse(f"There is no {ticker} position to move a stop on.")
        q = self.prices(ticker) or {}
        long = lots[0]["side"] == "long"
        ref_px = q.get("bid") if long else q.get("ask")
        if ref_px is None:
            raise E.Refuse(f"There is no price for {ticker}: the stop was not moved.")
        if (price >= ref_px) if long else (price <= ref_px):
            raise E.Refuse(f"A stop at {price:.2f} is on the wrong side of the price {ref_px:.2f}: it would fill at once.")
        st = self._stops(ticker)
        for r in lots:
            r["stop_price"] = price
            o = st.get(r["ref"])
            if o:
                self.b.amend(o["id"], price=price)
        self.fit_stops(ticker)
        self._save()
        return {"ok": True, "stop": price}

    def stop_to_breakeven(self, ticker: str) -> dict:
        """The stop to the entry plus the spread and the fees of both sides, so a stop there comes out near zero."""
        self._guard()
        self._ingest()
        lots = self.lots(ticker)
        if not lots:
            raise E.Refuse(f"There is no {ticker} position.")
        sh = sum(r["shares"] for r in lots)
        en = sum(r["shares"] * r["entry"] for r in lots) / sh
        q = self.prices(ticker) or {}
        spread = max(0.0, (q.get("ask") or 0) - (q.get("bid") or 0)) if q.get("ask") and q.get("bid") else 0.0
        return {**self.move_stop(ticker, E.breakeven(lots[0]["side"], en, sh, self.sched, spread)), "breakeven": True}

    def close_all(self, ticker: str) -> dict:
        """Get out of the whole position. The result is always one of three: "flat", "protected" (still in, the old stop is back) or
        "alarm" (still in and NOT protected: loud)."""
        self._guard()
        self._ingest()
        lots = self.lots(ticker)
        if not lots:
            raise E.Refuse(f"There is no {ticker} position to close.")
        long = lots[0]["side"] == "long"
        m = self.cfg["manage"]
        old = {r["ref"]: r.get("stop_price") for r in lots}
        old_lvl = [v for v in old.values() if v is not None]
        for o in [x for x in self.b.orders() if x["ticker"] == ticker]:      # 1. cancel every order on the ticker, and see each one confirmed
            self.b.cancel(o["id"])
        if any(x["ticker"] == ticker and x["status"] == "working" for x in self.b.orders()):
            return self._alarm(ticker, "an order on it could not be cancelled")
        pos = self.b.positions()                                              # 2. read the position again
        if pos is None:
            return self._protect(ticker, old, "the position list did not load")
        p = next((x for x in pos if x["ticker"] == ticker), None)
        self._ingest()
        if p is None:                                                         # the stop filled in the meantime: already out, no second sell
            self._save()
            return {"result": "flat", "reason": "The stop filled in the meantime: you were already out, so no sell was sent."}
        act = "SELL" if long else "BUY"
        q = self.prices(ticker) or {}
        mid = E.rnd((q["bid"] + q["ask"]) / 2)
        s = self.b.place_order(ticker, act, p["shares"], "limit", mid, reason="Close all")   # 3. the middle of the bid and ask
        through = False
        for step in range(2):
            waited = 0
            while waited < m["close_wait_seconds"] and self._ord(s["id"])["status"] == "working":
                q = self.prices(ticker) or q
                if step == 0 and old_lvl and ((q["bid"] <= max(old_lvl)) if long else (q["ask"] >= min(old_lvl))):
                    through = True                                            # 5. price reached the old stop: go straight to the last step
                    break
                self.clock.sleep(1)
                waited += 1
            if self._ord(s["id"])["status"] != "working" or step == 1:
                break
            q = self.prices(ticker) or q                                      # 4. the SAME order, a little through the quote
            self.b.amend(s["id"], price=E.rnd(q["bid"] * (1 - m["close_through_pct"] / 100) if long else q["ask"] * (1 + m["close_through_pct"] / 100)))
        if self._ord(s["id"])["status"] == "working":                      # 6. still not filled: cancel it and put the old stop back
            self.b.cancel(s["id"])
        self._ingest()
        if not self.lots(ticker):
            self._save()
            return {"result": "flat", "reason": None, "through_stop": through}
        return self._protect(ticker, old, "the close did not fill" if self._ord(s["id"])["filled"] == 0 else "only part of the close filled")

    def _protect(self, ticker: str, old: dict, why: str) -> dict:
        """Put the old stops back over the shares still held; if they are not all covered afterwards, that is the alarm."""
        for r in self.lots(ticker):
            if r.get("stop_price") is None:
                r["stop_price"] = old.get(r["ref"])
        try:
            self.fit_stops(ticker)
        except Exception:  # noqa: BLE001
            pass
        st = self._stops(ticker)
        if all(st.get(r["ref"]) and st[r["ref"]]["qty"] == r["shares"] for r in self.lots(ticker)):
            self._save()
            return {"result": "protected", "reason": f"Still in {ticker}: {why}, and the old stop is back over every share."}
        return self._alarm(ticker, f"{why}, and the stop could not be put back")

    def _alarm(self, ticker: str, why: str) -> dict:
        msg = f"ALARM: {ticker} is still held and NOT fully protected: {why}."
        self.alarms.append(msg)
        return {"result": "alarm", "reason": msg}

    # ---------------------------------------------------------------- the watchdog
    def watchdog(self) -> list:
        """One pass. It may only make things smaller or safer: it cuts an oversized stop, cancels a stop left over on a position that is
        truly gone, switches orders off when the connection is lost, and alarms. It never opens a trade and never makes a stop bigger.
        "I cannot see the position" is never "the position is gone": while the list has not loaded, no stop is touched."""
        did = []
        try:
            pos = self.b.positions()
            orders = self.b.orders()
        except BrokerDown:
            if self.orders_on or not self.prices_old:
                did.append("Connection lost: orders are switched off and every price is marked old. No stop was touched.")
            self.orders_on, self.prices_old = False, True
            self._flat_seen = set()
            return did
        if pos is None:
            self._flat_seen = set()
            return ["The position list has not loaded yet: nothing was changed."]
        try:
            self._ingest()
        except BrokerDown:
            return did
        now = self._now()
        held = {p["ticker"]: p for p in pos}
        stops: dict = {}
        for o in orders:
            if o["type"] == "STP" and o["status"] == "working":
                stops.setdefault(o["ticker"], []).append(o)
        entries = {o["ticker"] for o in orders if o["type"] != "STP"}
        for tk, p in held.items():
            ss = [o for o in stops.get(tk, []) if o["action"] == ("SELL" if p["side"] == "long" else "BUY")]
            tot = sum(o["qty"] for o in ss)
            over = tot - p["shares"]
            for o in sorted(ss, key=lambda o: -o["qty"]):            # a stop bigger than the position: cut to the shares held
                if over <= 0:
                    break
                cut = min(over, o["qty"])
                if o["qty"] - cut > 0:
                    self.b.amend(o["id"], qty=o["qty"] - cut)
                else:
                    self.b.cancel(o["id"])
                over -= cut
                did.append(f"{tk}: the stop was bigger than the position, so it was cut to the {p['shares']} shares held.")
            ours = any(r["ticker"] == tk and r["shares"] > 0 for r in self.state["trades"].values())
            if tot < p["shares"]:
                t0 = self._no_stop_since.setdefault(tk, now)
                wait = self.cfg["watchdog"]["no_stop_seconds" if ours else "hand_no_stop_seconds"]
                key = f"nostop-{tk}"
                if now - t0 >= wait and key not in self.alerts:
                    self.alerts.append(key)
                    msg = f"ALARM: {tk} has {p['shares'] - tot} share{'s' if p['shares'] - tot != 1 else ''} with no stop."
                    self.alarms.append(msg)
                    did.append(msg)
            else:
                self._no_stop_since.pop(tk, None)
                if f"nostop-{tk}" in self.alerts:
                    self.alerts.remove(f"nostop-{tk}")
            for r in self.lots(tk):                                   # 3R reached: one alert
                q = self.prices(tk) or {}
                px = q.get("last") or q.get("bid")
                rps = (r["entry"] - r["original_stop"]) if r["side"] == "long" else (r["original_stop"] - r["entry"])
                key = f"r-{r['ref']}"
                if px and rps > 0 and key not in self.alerts and ((px - r["entry"]) if r["side"] == "long" else (r["entry"] - px)) / rps >= self.cfg["watchdog"]["alert_r"]:
                    self.alerts.append(key)
                    did.append(f"{tk} has reached {self.cfg['watchdog']['alert_r']:g}R.")
        flat = {tk for tk in stops if tk not in held and tk not in entries}
        for tk in sorted(flat & self._flat_seen):                     # flat on two loaded reads in a row: the position is truly gone
            for o in stops[tk]:
                self.b.cancel(o["id"])
                did.append(f"{tk}: flat, with a stop left over; it was cancelled after the position was confirmed gone.")
        self._flat_seen = flat
        return did
