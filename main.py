#!/usr/bin/env python3
"""Pump.fun 6H sprint: ride the second wave, not the first spike.

Fresh logic for Dec 16 (yesterday's entry bought the dip after a burst;
this one does the opposite test). A curve qualifies only when demand
is broad AND accelerating into strength:

- Over a 300-slot (~2 min) window: >=14 buys from >=8 distinct
  wallets, >=0.80 SOL net inflow, no single wallet over 45% of buy
  flow (breadth, not one whale painting the tape).
- Price up 15-60% from the window open and still within 12% of the
  window peak (strength intact; a faded spike is somebody else's exit).
- The last 60 slots contribute >=35% of the window's net inflow:
  flow is speeding up, the second wave is arriving now.
- Curve age <=1200 slots, real reserves 6-90 SOL (past the dust
  phase, before the crowded top). Stake 0.09 SOL, max 5 open,
  one entry per curve ever.

Exits: +55% take, -10% stop, trailing exit once peak gain >=+30%
and gain gives back 18 points from that peak (revision 1: the first
version's +45%/+25%-arm/15-point trail cut winners early on the
synthetic burst tape; letting the second wave run paid better),
900-slot time stop,
or a single >=0.50 SOL sell (somebody big is leaving).

Account guards: no new entries after -0.75 SOL realized; profit lock
at +1.20 SOL realized once >=22 mints round-tripped (guardrail needs
>=20 distinct mints, max drawdown <=50%, net PnL > 0 to be paid).
If 20,000 slots pass with fewer than 20 distinct mints touched, the
entry gate relaxes (breadth/flow/rise thresholds roughly halved) so
the distinct-mints guardrail is not failed by selectivity.
Deterministic integer math; no clock, no randomness.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bot  # noqa: E402

SOL = makefun_bot.LAMPORTS_PER_SOL
STAKE, MIN_STAKE = 90_000_000, 30_000_000
MAX_OPEN = 5
BUY_SLIP, SELL_SLIP = 600, 10000
WINDOW, RECENT = 300, 60
MAX_AGE = 1200
RES_LO, RES_HI = 6 * SOL, 90 * SOL
TAKE, STOP = 5500, 1000
TRAIL_ARM, TRAIL_GIVEBACK = 3000, 1800
HOLD_MAX = 900
DUMP = 500_000_000
LOSS_CAP = 750_000_000
PROFIT_LOCK, LOCK_MIN = 1_200_000_000, 22
RELAX_AFTER, RELAX_TARGET = 20_000, 20

# (need_buys, need_wallets, need_flow, rise_lo, rise_hi, peak_gap_max, top_max)
STRICT = (14, 8, 800_000_000, 1500, 6000, 1200, 4500)
RELAXED = (8, 5, 350_000_000, 500, 8000, 2000, 6000)

tracks = {}
pending_buy, pending_sell = set(), set()
realized = 0
closed = set()
cost = {}
peak_gain = {}
first_slot = None


class Track:
    __slots__ = ("born", "tape", "done", "entry_slot")

    def __init__(self, born):
        self.born, self.tape, self.done, self.entry_slot = born, [], False, -1


def bps(top, base):
    if top[1] <= 0 or base[1] <= 0 or base[0] <= 0:
        return None
    return top[0] * base[1] * 10000 // (top[1] * base[0]) - 10000


def read(track, slot, span):
    fresh = [x for x in track.tape if x[0] > slot - span]
    if not fresh:
        return None
    flow = buys = buy_flow = worst_sell = 0
    per_wallet = {}
    peak = (0, 1)
    for _, is_buy, amount, user, num, den in fresh:
        if num * peak[1] > peak[0] * den:
            peak = (num, den)
        if is_buy:
            flow += amount
            buy_flow += amount
            buys += 1
            per_wallet[user] = per_wallet.get(user, 0) + amount
        else:
            flow -= amount
            worst_sell = max(worst_sell, amount)
    top = max(per_wallet.values()) * 10000 // buy_flow if buy_flow else 10000
    return {"flow": flow, "buys": buys, "wallets": len(per_wallet), "top": top,
            "worst_sell": worst_sell, "first": (fresh[0][4], fresh[0][5]),
            "last": (fresh[-1][4], fresh[-1][5]), "peak": peak}


def on_batch(state, batch):
    global realized, first_slot
    slot = state.slot
    if first_slot is None:
        first_slot = slot
    for fill in batch["fills"]:
        mint = fill["mint"]
        if fill["side"] == "buy":
            pending_buy.discard(mint)
            if fill["status"] == "filled":
                cost[mint] = int(fill["quote_lamports"])
                peak_gain[mint] = 0
                t = tracks.get(mint)
                if t is not None:
                    t.done, t.entry_slot = True, fill["slot"]
        else:
            pending_sell.discard(mint)
            if fill["status"] == "filled":
                realized += int(fill["quote_lamports"]) - cost.pop(mint, 0)
                peak_gain.pop(mint, None)
                closed.add(mint)
    live, seen = [], set()
    for e in batch["events"]:
        mint = e["mint"]
        if e["event"] == "CreateEvent":
            tracks.setdefault(mint, Track(e["slot"]))
        elif e["event"] == "TradeEvent":
            t = tracks.get(mint)
            if t is None:
                t = tracks[mint] = Track(e["slot"])
            t.tape.append((e["slot"], bool(e["is_buy"]), int(e["sol_amount"]),
                           e["user"], int(e["virtual_quote_reserves"]),
                           int(e["virtual_token_reserves"])))
            while t.tape and t.tape[0][0] <= slot - WINDOW:
                t.tape.pop(0)
            if mint not in seen:
                seen.add(mint)
                live.append(mint)
    orders = []
    limit = state.hello["caps"]["max_orders_per_batch"]
    for mint, hold in list(state.positions.items()):
        if len(orders) >= limit:
            return orders
        if mint in pending_sell or hold.cost_lamports <= 0:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete or curve.virtual_token_reserves <= 0:
            continue
        value = hold.token_amount * curve.virtual_quote_reserves // curve.virtual_token_reserves
        gain = value * 10000 // hold.cost_lamports - 10000
        peak_gain[mint] = max(peak_gain.get(mint, 0), gain)
        t = tracks.get(mint)
        sell = gain >= TAKE or gain <= -STOP
        if peak_gain[mint] >= TRAIL_ARM and gain <= peak_gain[mint] - TRAIL_GIVEBACK:
            sell = True
        if t is not None and t.entry_slot >= 0 and slot - t.entry_slot > HOLD_MAX:
            sell = True
        if not sell and t is not None:
            recent = read(t, slot, RECENT)
            if recent is not None and recent["worst_sell"] >= DUMP:
                sell = True
        if sell:
            orders.append({"side": "sell", "mint": mint,
                           "token_amount": hold.token_amount,
                           "max_slippage_bps": SELL_SLIP})
            pending_sell.add(mint)
    if realized <= -LOSS_CAP:
        return orders
    if realized >= PROFIT_LOCK and len(closed) >= LOCK_MIN:
        return orders
    distinct = len(closed | set(state.positions))
    gate = RELAXED if (slot - first_slot > RELAX_AFTER
                       and distinct < RELAX_TARGET) else STRICT
    need_buys, need_wallets, need_flow, rise_lo, rise_hi, gap_max, top_max = gate
    room = min(MAX_OPEN, state.hello["caps"]["max_open_positions"]) \
        - state.committed_position_count()
    cash, tx = state.free_cash_lamports(), state.tx_fee_lamports()
    for mint in live:
        if room <= 0 or len(orders) >= limit:
            break
        t, curve = tracks[mint], state.curves.get(mint)
        if curve is None or curve.complete or t.done:
            continue
        if mint in state.positions or mint in pending_buy:
            continue
        if slot - t.born > MAX_AGE:
            continue
        if not RES_LO <= curve.real_quote_reserves <= RES_HI:
            continue
        s = read(t, slot, WINDOW)
        if s is None or s["flow"] < need_flow or s["buys"] < need_buys:
            continue
        if s["wallets"] < need_wallets or s["top"] > top_max:
            continue
        rise = bps(s["last"], s["first"])
        gap = bps(s["peak"], s["last"])
        if rise is None or gap is None:
            continue
        if not rise_lo <= rise <= rise_hi or gap > gap_max:
            continue
        recent = read(t, slot, RECENT)
        if recent is None or recent["flow"] * 100 < s["flow"] * 35:
            continue
        size = min(STAKE, state.max_buy_lamports(mint))
        if size < MIN_STAKE or cash < size + tx:
            continue
        orders.append({"side": "buy", "mint": mint, "quote_lamports": size,
                       "max_slippage_bps": BUY_SLIP})
        pending_buy.add(mint)
        cash -= size + tx
        room -= 1
    return orders


if __name__ == "__main__":
    makefun_bot.run(on_batch)
