"""The order flow on the pretend broker: the build guide's checklist (entry E1-E4, managing M1-M6, failures F1-F4).
Every entry and managing test runs for a long AND for a short (M6). Nothing here touches a real broker: there is none."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from trade_cockpit import engine as E  # noqa: E402
from trade_cockpit.broker import PretendBroker  # noqa: E402
from trade_cockpit.orders import Cockpit  # noqa: E402

NY = ZoneInfo("America/New_York")
CFG = E.load_config()
SIDES = pytest.mark.parametrize("side", ["long", "short"])
TK = "NTSK"
REGULAR = datetime(2026, 12, 21, 10, 30, tzinfo=NY)       # a Monday, the regular session
PREMARKET = datetime(2026, 12, 21, 8, 30, tzinfo=NY)


class Clock:
    def __init__(self, t):
        self.t, self.on_sleep = t, None

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += timedelta(seconds=s)
        if self.on_sleep:
            self.on_sleep(self)


class Rig:
    def __init__(self, side, tmp_path, t0=REGULAR, doc=None, lock="normal"):
        self.side, self.long, self.tmp = side, side == "long", tmp_path
        self.clock = Clock(t0)
        self.b = PretendBroker(doc, now=self.clock.now)
        self.b.set_quote(TK, 34.66, 34.68)
        self.feed = {TK: {"day": 33.10 if self.long else 36.20}}
        self.ck = self.cockpit(lock)

    def cockpit(self, lock="normal"):
        ck = Cockpit(self.b, CFG, 620.0, self.clock, self.b.quote, stop_feed=lambda tk, side, key: self.feed[tk][key],
                     state_path=self.tmp / "cockpit_state.json", account=66_699.0)
        ck.risk_lock = lock
        ck.refresh_curve([])
        return ck

    def ticket(self, **kw):
        return {"ticker": TK, "side": self.side, "kind": "market", "stop_key": "day", **kw}

    def enter(self, **kw):
        """A review, then the PM's two clicks: orders on, then Buy or Short."""
        rv = self.ck.review(self.ticket(**kw))
        assert rv["ok"], rv["reason"]
        self.ck.set_orders(True)
        got = self.ck.enter(rv)
        assert got["ok"], got["reason"]
        return rv, got

    def shares(self):
        p = next((x for x in self.b.positions() if x["ticker"] == TK), None)
        return 0 if p is None else p["shares"]

    def stops(self):
        return [o for o in self.b.orders() if o["ticker"] == TK and o["type"] == "STP" and o["status"] == "working"]

    def stop_shares(self):
        return sum(o["qty"] for o in self.stops())

    def sends(self, kind=None):
        return [o for o in self.b.sent if kind is None or o["type"] == kind]


@pytest.fixture
def rig(tmp_path):
    n = [0]

    def make(side, **kw):          # each rig has its own folder, so its own saved state
        n[0] += 1
        d = tmp_path / f"rig{n[0]}"
        d.mkdir()
        return Rig(side, d, **kw)
    return make


# ---------------------------------------------------------------- entry
@SIDES
def test_E1_the_entry_and_its_stop_go_out_together_with_the_same_size(rig, side):
    r = rig(side)
    rv, got = r.enter()
    ent, stp = r.b.sent[0], r.b.sent[1]
    assert len(r.b.sent) == 2 and stp["parent"] == ent["id"] and ent["qty"] == stp["qty"] == rv["shares"] == got["shares"]
    assert ent["action"] == ("BUY" if r.long else "SELL") and stp["action"] == ("SELL" if r.long else "BUY") and stp["type"] == "STP"
    assert r.shares() == r.stop_shares() == rv["shares"] and r.stops()[0]["price"] == r.feed[TK]["day"]
    lot = r.b.paper_doc()["trades"][0]                              # the book is in the paper book's shape, with the original stop on it
    assert lot["initial_stop"] == lot["stop"] == r.feed[TK]["day"] and lot["stop_shares"] == lot["shares"] and lot["shares_seen"] == rv["shares"]
    assert lot["stop_source"] == "day" and lot["status"] == "open" and lot["side"] == side
    assert rv["loss"] <= 620.0 and rv["position_pct"] is not None   # the four things he reads: shares, stop, the loss if stopped, the position size


@SIDES
def test_E1_the_trade_is_on_disk_with_its_original_stop_before_anything_is_sent(rig, side):
    r = rig(side)
    seen_on_disk = []
    real = r.b.place_bracket

    def spy(*a, **k):
        seen_on_disk.append(json.loads((r.tmp / "cockpit_state.json").read_text()))
        return real(*a, **k)
    r.b.place_bracket = spy
    rv, got = r.enter()
    rec = seen_on_disk[0]["trades"][got["ref"]]
    assert rec["original_stop"] == r.feed[TK]["day"] and rec["shares_seen"] == rv["shares"]


@SIDES
def test_E2_five_fast_clicks_send_one_order(rig, side):
    r = rig(side)
    rv = r.ck.review(r.ticket())
    r.ck.set_orders(True)
    res = [r.ck.enter(rv) for _ in range(5)]
    assert [x["ok"] for x in res] == [True, False, False, False, False] and len(r.sends("STP")) == 1 and len(r.b.sent) == 2
    assert "already used" in res[1]["reason"]
    again = r.ck.enter(r.ck.review(r.ticket()))                     # even a NEW review on the same ticker a moment later is not a second trade
    assert not again["ok"] and len(r.b.sent) == 2


@SIDES
def test_E3_stop_moved_price_jumped_old_price_or_expired_review_send_nothing(rig, side):
    for change, word in (("stop", "stop level moved"), ("jump", "jumped"), ("old", "too old"), ("expired", "expired"), ("session", "session changed")):
        r = rig(side)
        rv = r.ck.review(r.ticket())
        r.ck.set_orders(True)
        if change == "stop":
            r.feed[TK]["day"] += 0.15 if r.long else -0.15
        elif change == "jump":
            r.b.set_quote(TK, 35.16, 35.18) if r.long else r.b.set_quote(TK, 34.16, 34.18)
        elif change == "old":
            r.clock.sleep(11)                                       # the quote is now 11 seconds old
        elif change == "expired":
            r.clock.sleep(16)
            r.b.set_quote(TK, 34.66, 34.68)
        elif change == "session":
            r.clock.t = datetime(2026, 12, 21, 16, 0, 2, tzinfo=NY)
            r.b.set_quote(TK, 34.66, 34.68)
            rv["at"] = r.ck._reviews[rv["id"]] = r.clock.now().timestamp() - 1
        got = r.ck.enter(rv)
        assert not got["ok"] and word in got["reason"], (change, got)
        assert r.b.sent == [] and r.shares() == 0, change


@SIDES
def test_E3_a_bigger_fresh_size_sends_no_more_than_he_saw_and_a_smaller_one_sends_the_smaller(rig, side):
    r = rig(side)
    rv = r.ck.review(r.ticket())
    r.ck.set_orders(True)
    r.b.set_quote(TK, 34.56, 34.58) if r.long else r.b.set_quote(TK, 34.76, 34.78)     # a better price: the fresh size is bigger
    got = r.ck.enter(rv)
    assert got["ok"] and got["shares"] == rv["shares"]
    r2 = rig(side)
    rv2 = r2.ck.review(r2.ticket())
    r2.ck.set_orders(True)
    r2.b.set_quote(TK, 34.86, 34.88) if r2.long else r2.b.set_quote(TK, 34.46, 34.48)  # a worse price, inside a quarter of the stop distance
    got2 = r2.ck.enter(rv2)
    assert got2["ok"] and got2["shares"] < rv2["shares"] and r2.stop_shares() == r2.shares() == got2["shares"]


@SIDES
def test_E4_orders_off_nothing_is_sent_whatever_the_page_asks_for(rig, side):
    r = rig(side)
    rv = r.ck.review(r.ticket())
    assert r.ck.orders_on is False                                  # a fresh cockpit: off
    for ask in (rv, {**rv, "shares": 99999}, {"ticker": TK, "side": side, "entry": 1, "stop": 0.5, "shares": 10, "id": "made-up"}, {}):
        got = r.ck.enter(ask)
        assert not got["ok"] and "switched off" in got["reason"]
    assert r.b.sent == []
    for call in (lambda: r.ck.trim(TK, 50), lambda: r.ck.move_stop(TK, 30), lambda: r.ck.stop_to_breakeven(TK), lambda: r.ck.close_all(TK)):
        with pytest.raises(E.Refuse, match="switched off"):
            call()
    assert r.b.sent == [] and r.b.log == []


@SIDES
def test_other_hard_blocks_refuse_with_one_plain_reason(rig, side):
    def attempt(setup, word, pre=None):
        r = rig(side)
        if pre:
            pre(r)
        rv = r.ck.review(r.ticket())
        r.ck.set_orders(True)
        setup(r)
        n = len(r.b.sent)
        got = r.ck.enter(rv)
        assert not got["ok"] and word in got["reason"], (word, got)
        assert len(r.b.sent) == n
    attempt(lambda r: setattr(r.b, "connected", False), "Not connected")
    attempt(lambda r: setattr(r.b, "account", "OTHER"), "account changed")
    attempt(lambda r: setattr(r.b, "read_only", True), "read-only")
    attempt(lambda r: r.b.set_quote(TK, 34.66, 34.68, live=False), "delayed")
    attempt(lambda r: r.b.set_quote(TK, None, 34.68), "no clean bid and ask")
    attempt(lambda r: r.b.set_quote(TK, 33.0, 33.02) if r.long else r.b.set_quote(TK, 36.3, 36.32), "through the stop")
    attempt(lambda r: r.b.place_order(TK, "BUY", 5, "stop", 40.0), "already has a working entry or an order the cockpit does not know")
    attempt(lambda r: setattr(r.b, "positions_loaded", False), "has not loaded")
    other = {"version": 1, "trades": [{"id": "H1", "ticker": TK, "side": "short" if side == "long" else "long", "shares": 10, "entry": 34.0, "stop": None, "status": "open"}]}
    r = rig(side, doc=other)
    rv = r.ck.review(r.ticket())
    r.ck.set_orders(True)
    assert "other side" in r.ck.enter(rv)["reason"] and r.b.sent == []
    if side == "short":
        attempt(lambda r: setattr(r.b, "borrowable", False), "borrow")
    r = rig(side)
    assert "typing mistake" in r.ck.review(r.ticket(kind="limit", limit=40.0))["reason"]     # a limit more than 5% from the price
    assert "wrong side" in r.ck.review(r.ticket(stop_key="typed", stop=35.5 if r.long else 34.0))["reason"] or "through the stop" in r.ck.review(r.ticket(stop_key="typed", stop=35.5 if r.long else 34.0))["reason"]


def test_a_trade_closing_since_the_curve_was_read_refuses_to_size_until_it_is_refreshed(rig):
    r = rig("long")
    r.enter()
    r.clock.sleep(30)
    r.b.set_quote(TK, 34.66, 34.68)
    assert r.ck.close_all(TK)["result"] == "flat"
    rv = r.ck.review(r.ticket())
    assert not rv["ok"] and "closed since the risk was last read" in rv["reason"]
    r.ck.refresh_curve([-0.02])
    assert r.ck.review(r.ticket())["ok"]


def test_outside_regular_hours_market_is_a_limit_through_the_quote_and_the_ticket_warns_the_stop_sleeps(rig):
    r = rig("long", t0=PREMARKET)
    rv = r.ck.review(r.ticket())
    assert rv["entry"] == E.rnd(34.68 * 1.001) and any("sleeps" in w for w in rv["warn"])
    r.ck.set_orders(True)
    got = r.ck.enter(rv)
    assert got["ok"] and r.b.sent[0]["type"] == "LMT" and r.b.sent[0]["price"] == rv["entry"]
    r2 = rig("long", t0=PREMARKET)
    rv2 = r2.ck.review(r2.ticket(kind="stop", limit=35.0))
    r2.ck.set_orders(True)
    assert "stop entry" in r2.ck.enter(rv2)["reason"] and r2.b.sent == []                      # stop entries are refused outside regular hours
    shut = rig("long", t0=datetime(2026, 12, 26, 10, 30, tzinfo=NY))
    rv3 = shut.ck.review(shut.ticket())
    assert rv3["planning_only"]
    shut.ck.set_orders(True)
    assert "planning size only" in shut.ck.enter(rv3)["reason"] and shut.b.sent == []          # a planning size can never be sent


# ---------------------------------------------------------------- managing
@SIDES
def test_M1_after_every_trim_stop_shares_equal_shares_held(rig, side):
    r = rig(side)
    rv, _ = r.enter()
    held = rv["shares"]
    for pct in (10, 20, 25, 33, 50):
        want = int(held * pct / 100)
        t = r.ck.trim(TK, pct)
        held -= want
        assert t["sold"] == want and r.shares() == held == r.stop_shares(), pct
        amend = [x for x in r.b.log if x[0] in ("amend", "order")][-2:]
        assert amend[0][0] == "amend" and amend[1][0] == "order"                # the stop was made smaller FIRST, then the sell went
    doc = r.b.paper_doc()
    assert sum(t["shares"] for t in doc["trades"] if t.get("trim_of")) == rv["shares"] - held      # each trim is its own closed record in the paper book's shape
    assert r.ck.position(TK, 36.0)["trimmed_pct"] == E.rnd((1 - held / rv["shares"]) * 100, 0)


@SIDES
def test_M2_the_trim_does_not_fill_the_stop_covers_everything_again(rig, side):
    r = rig(side)
    rv, _ = r.enter()
    r.b.plan = ["none"]
    t = r.ck.trim(TK, 33)
    assert t["sold"] == 0 and not t["ok"] and "covers every share again" in t["reason"]
    assert r.shares() == rv["shares"] == r.stop_shares()
    assert not [o for o in r.b.orders() if o["type"] != "STP"]                    # the unfilled sell is gone, not left working


@SIDES
def test_M3_the_stop_fills_during_a_close_no_second_sell_goes_out(rig, side):
    r = rig(side)
    rv, got = r.enter()
    r.b.cancel_too_late.add(got["ref"])                                           # the stop fills just as the cancel reaches it
    n = len(r.b.sent)
    res = r.ck.close_all(TK)
    assert res["result"] == "flat" and "already out" in res["reason"]
    assert len(r.b.sent) == n and r.shares() == 0                                 # no sell was sent, and nothing flipped to the other side
    assert not r.b.positions()


@SIDES
def test_M4_the_close_does_not_fill_the_old_stop_is_back(rig, side):
    r = rig(side)
    rv, _ = r.enter()
    r.ck.move_stop(TK, 33.60 if r.long else 35.70)
    r.b.plan = ["none", "none"]                                                   # not at the middle, not through the quote either
    t0 = r.clock.now()
    res = r.ck.close_all(TK)
    assert res["result"] == "protected" and "old stop is back" in res["reason"]
    assert r.shares() == rv["shares"] == r.stop_shares() and r.stops()[0]["price"] == (33.60 if r.long else 35.70)
    assert (r.clock.now() - t0).total_seconds() == 20                             # 10 seconds at the middle, 10 more through the quote
    close = [o for o in r.b.sent if o.get("reason") == "Close all"]
    assert len(close) == 1 and close[0]["type"] == "LMT" and close[0]["price"] == 34.67     # ONE order, first at the middle, then changed (not a second order)
    assert not [o for o in r.b.orders() if o["type"] != "STP"]


@SIDES
def test_M4_close_all_ends_flat_protected_or_with_a_loud_alarm(rig, side):
    r = rig(side)
    r.enter()
    assert r.ck.close_all(TK)["result"] == "flat" and r.shares() == 0 and r.stops() == []       # filled at the middle
    r = rig(side)
    r.enter()
    r.b.plan = ["none", "fill"]                                                   # filled only after the same order went through the quote
    assert r.ck.close_all(TK)["result"] == "flat" and len([o for o in r.b.sent if o.get("reason") == "Close all"]) == 1
    r = rig(side)
    rv, _ = r.enter()
    r.b.plan = [("partial", 40), "none"]                                          # part of the close fills: the rest is protected at the right size
    res = r.ck.close_all(TK)
    assert res["result"] == "protected" and r.shares() == rv["shares"] - 40 == r.stop_shares()
    r = rig(side)
    r.enter()
    r.b.plan = ["none", "none"]
    real = r.b.place_order
    r.b.place_order = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("rejected")) if a[3] == "stop" else real(*a, **k)   # the stop cannot be put back
    res = r.ck.close_all(TK)
    assert res["result"] == "alarm" and res["reason"].startswith("ALARM") and r.ck.alarms


@SIDES
def test_M4_price_reaching_the_old_stop_goes_straight_through_the_quote(rig, side):
    r = rig(side)
    r.enter()
    r.b.plan = ["none", "fill"]
    t0 = r.clock.now()

    def drop(clock):
        if (clock.now() - t0).total_seconds() == 3:
            r.b.set_quote(TK, 33.05, 33.07) if r.long else r.b.set_quote(TK, 36.23, 36.25)
    r.clock.on_sleep = drop
    res = r.ck.close_all(TK)
    assert res["result"] == "flat" and res["through_stop"] and (r.clock.now() - t0).total_seconds() == 3


@SIDES
def test_M5_a_part_fill_leaves_a_stop_of_the_right_size(rig, side):
    r = rig(side)                                                                 # the entry part fills
    rv = r.ck.review(r.ticket())
    r.ck.set_orders(True)
    r.b.plan = [("partial", 70)]
    got = r.ck.enter(rv)
    assert got["ok"] and got["shares"] == 70 and r.shares() == 70 == r.stop_shares() and not got["working"]
    r = rig(side, t0=PREMARKET)                                                   # outside regular hours: the rest is cancelled after 10 seconds
    rv = r.ck.review(r.ticket())
    r.ck.set_orders(True)
    r.b.plan = [("partial", 25)]
    t0 = r.clock.now()
    got = r.ck.enter(rv)
    assert got["shares"] == 25 == r.stop_shares() == r.shares() and (r.clock.now() - t0).total_seconds() == 10
    assert not [o for o in r.b.orders() if o["type"] != "STP"]
    r = rig(side)                                                                 # the trim part fills
    rv, _ = r.enter()
    r.b.plan = [("partial", 11)]
    t = r.ck.trim(TK, 50)
    assert t["sold"] == 11 and r.shares() == rv["shares"] - 11 == r.stop_shares() and "11 of" in t["reason"]
    r = rig(side)                                                                 # nothing fills at all: no trade is left on the record, no stop is left working
    rv = r.ck.review(r.ticket(kind="limit", limit=34.60 if r.long else 34.75))
    r.ck.set_orders(True)
    r.b.plan = ["none"]
    got = r.ck.enter(rv)
    assert got["ok"] and got["shares"] == 0 and got["working"] and r.stops() == [] and r.shares() == 0


@SIDES
def test_M_a_stop_is_never_bigger_than_the_position_and_the_stop_moves_keep_R(rig, side):
    r = rig(side)
    rv, got = r.enter()
    px = 37.84 if r.long else 31.58                                               # +2R either way
    r.b.set_quote(TK, px - 0.01, px + 0.01)
    before = r.ck.position(TK, px)
    be = r.ck.stop_to_breakeven(TK)
    assert be["ok"] and ((be["stop"] > 34.68) if r.long else (be["stop"] < 34.66))
    after = r.ck.position(TK, px)
    assert before["r"] == after["r"] == 2.0 and after["risk_usd"] == 0.0 and after["stop"] == be["stop"]     # moving the stop never changes R
    assert r.b.paper_doc()["trades"][0]["initial_stop"] == r.feed[TK]["day"]
    with pytest.raises(E.Refuse, match="wrong side"):
        r.ck.move_stop(TK, px + 1 if r.long else px - 1)
    with pytest.raises(E.Refuse):
        r.ck.move_stop(TK, "abc")
    with pytest.raises(E.Refuse, match="not one of the buttons"):
        r.ck.trim(TK, 40)
    r.b.amend(r.stops()[0]["id"], qty=rv["shares"] + 50)                          # someone made the stop bigger than the position
    did = r.ck.watchdog()
    assert any("cut" in d for d in did) and r.stop_shares() == r.shares() == rv["shares"]


@SIDES
def test_an_add_is_its_own_bracket_with_its_own_stop_and_is_not_a_new_trade(rig, side):
    r = rig(side, lock="reduced")
    rv1, g1 = r.enter()
    r.clock.sleep(30)
    r.b.set_quote(TK, 35.50, 35.52) if r.long else r.b.set_quote(TK, 33.80, 33.82)
    r.feed[TK]["day"] = 34.90 if r.long else 34.40
    rv2 = r.ck.review(r.ticket())
    g2 = r.ck.enter(rv2)
    assert g2["ok"] and len(r.stops()) == 2 and r.stop_shares() == r.shares() == rv1["shares"] + rv2["shares"]
    lots = [t for t in r.b.paper_doc()["trades"] if t["status"] == "open"]
    assert lots[1]["add_to"] == g1["ref"] and lots[0]["add_to"] is None
    v = E.lots_view(lots)
    px = 36.5 if r.long else 33.0
    row = r.ck.position(TK, px)
    sgn = 1 if r.long else -1
    assert row["r"] == E.rnd(sgn * (px - v["entry"]) / (sgn * (v["entry"] - v["original_stop"])), 2)          # share-weighted entry and ORIGINAL stop
    rem = E.reminders(r.b.paper_doc()["trades"], [row], "2026-12-21", lambda iso: "2026-12-21", CFG["reminders"])
    assert rem["trades_today"] == 1
    t = r.ck.trim(TK, 50)                                                         # a trim across two lots still leaves stops equal to the shares held
    assert r.shares() == r.stop_shares() == rv1["shares"] + rv2["shares"] - t["sold"]


# ---------------------------------------------------------------- failures and the watchdog
@SIDES
def test_F1_connection_drops_while_holding_no_stop_is_cancelled(rig, side):
    r = rig(side)
    rv, _ = r.enter()
    r.b.connected = False
    n = len(r.b.log)
    did = r.ck.watchdog()
    assert r.ck.orders_on is False and r.ck.prices_old and any("Connection lost" in d for d in did)
    assert len(r.b.log) == n
    r.b.connected = True
    assert r.stop_shares() == rv["shares"] and [x for x in r.b.log if x[0] == "cancel"] == []
    r.ck.reconnect()
    assert r.ck.orders_on is False                                               # the reconnect begins with orders off
    assert r.ck.watchdog() == [] and r.stop_shares() == rv["shares"]


@SIDES
def test_F2_positions_load_slowly_after_a_restart_no_stop_is_cancelled_and_original_stops_are_kept(rig, side):
    r = rig(side)
    rv, got = r.enter()
    r.b.set_quote(TK, 37.83, 37.85) if r.long else r.b.set_quote(TK, 31.51, 31.53)
    r.ck.move_stop(TK, 34.0 if r.long else 35.3)
    r.ck = r.cockpit()                                                            # the program restarts; the broker's position list is slow to load
    r.b.positions_loaded = False
    for _ in range(5):
        r.clock.sleep(1)
        assert r.ck.watchdog() == ["The position list has not loaded yet: nothing was changed."]
    assert r.stop_shares() == rv["shares"] and [x for x in r.b.log if x[0] == "cancel"] == []
    assert r.ck.state["trades"][got["ref"]]["original_stop"] == r.feed[TK]["day"]
    r.b.positions_loaded = True
    assert r.ck.watchdog() == [] and r.stop_shares() == rv["shares"]


@SIDES
def test_F3_restart_with_an_open_trade_R_is_unchanged(rig, side):
    r = rig(side)
    rv, got = r.enter()
    px = 36.26 if r.long else 33.10
    r.b.set_quote(TK, px - 0.01, px + 0.01)
    r.ck.trim(TK, 33)
    r.ck.stop_to_breakeven(TK)
    before = r.ck.position(TK, px)
    doc = json.loads(json.dumps(r.b.paper_doc()))
    r2 = Rig(side, r.tmp, doc=doc)                                                # a new broker object from the saved book, a new cockpit from the saved state
    r2.b._fills, r2.b._seq = r.b._fills, r.b._seq
    after = r2.ck.position(TK, px)
    assert before["r"] == after["r"] and before["r"] is not None and after["original_stop"] == r.feed[TK]["day"]
    assert after["shares"] == before["shares"] == r2.stop_shares() and after["stop"] == before["stop"]
    rows = E.position_row(TK, [t for t in doc["trades"] if t["status"] == "open"], px, {"account": 66_699.0, "one_r": 620.0, "sched": E.schedule(CFG)})
    assert rows["r"] == before["r"]                                               # and the paper book's own record gives the same R


@SIDES
def test_F4_every_start_and_every_reconnect_begins_with_orders_off(rig, side):
    r = rig(side)
    assert r.ck.orders_on is False
    r.enter()
    assert r.ck.orders_on is True
    assert r.cockpit().orders_on is False                                         # a restart
    r.ck.reconnect()
    assert r.ck.orders_on is False                                                # a reconnect
    r.ck.set_orders(True)
    r.b.connected = False
    r.ck.watchdog()
    assert r.ck.orders_on is False                                                # a dropped connection switches them off
    src = (Path(__file__).resolve().parents[1] / "orders.py").read_text()
    assert src.count("self.orders_on = True") == 0 and src.count("set_orders(True)") == 1   # nothing in the flow switches orders on (the one mention is the docstring)


@SIDES
def test_the_watchdog_alarms_on_a_trade_with_no_stop_and_cancels_a_leftover_stop_only_when_truly_flat(rig, side):
    r = rig(side)
    rv, got = r.enter()
    r.b.cancel(r.stops()[0]["id"])                                                # the stop is gone (not by the cockpit)
    assert r.ck.watchdog() == []
    r.clock.sleep(2)
    assert r.ck.watchdog() == []
    r.clock.sleep(1)
    did = r.ck.watchdog()
    assert len(did) == 1 and did[0].startswith("ALARM") and "no stop" in did[0]   # 3 seconds for a cockpit trade
    assert r.ck.watchdog() == []                                                  # one alarm, not one a second
    hand = {"version": 1, "trades": [{"id": "H1", "ticker": "HAND", "shares": 10, "entry": 50.0, "stop": None, "status": "open"}]}
    h = rig(side, doc=hand)
    h.ck.watchdog()
    h.clock.sleep(119)
    assert h.ck.watchdog() == []
    h.clock.sleep(1)
    assert any("HAND" in d and "no stop" in d for d in h.ck.watchdog())           # 2 minutes for a trade opened by hand
    # flat with a stop left over: cancelled only after the list has loaded and shown the position gone twice
    r = rig(side)
    rv, got = r.enter()
    r.b.place_order(TK, "SELL" if r.long else "BUY", rv["shares"], "market")      # sold by hand: the stop is left over
    assert r.shares() == 0 and r.stop_shares() == rv["shares"]
    r.b.positions_loaded = False
    assert r.ck.watchdog() == ["The position list has not loaded yet: nothing was changed."] and r.stop_shares() == rv["shares"]
    r.b.positions_loaded = True
    assert r.ck.watchdog() == [] and r.stop_shares() == rv["shares"]              # seen flat once: not yet
    assert any("left over" in d for d in r.ck.watchdog()) and r.stops() == []     # seen flat twice: cancelled


@SIDES
def test_the_watchdog_only_makes_things_smaller_or_safer_and_alerts_once_at_3R(rig, side):
    r = rig(side)
    rv, got = r.enter()
    px = 39.5 if r.long else 30.0
    r.b.set_quote(TK, px - 0.01, px + 0.01)
    n = len(r.b.sent)
    did = r.ck.watchdog() + r.ck.watchdog() + r.ck.watchdog()
    assert did == [f"{TK} has reached 3R."]
    assert len(r.b.sent) == n and r.shares() == rv["shares"] == r.stop_shares()   # it sent no order and changed no stop
    r.b.amend(r.stops()[0]["id"], qty=rv["shares"] - 30)                          # a stop that is too small is NOT made bigger by the watchdog: it alarms
    r.clock.sleep(4)
    r.ck.watchdog()
    r.clock.sleep(4)
    r.ck.watchdog()
    assert any("no stop" in a for a in r.ck.alarms) and r.stop_shares() == rv["shares"] - 30 and len(r.b.sent) == n
