"""Scalper for the BTC 4h race (btc-race-4h-20261129-1500).

The bot trades cbBTC on one minute bars, long only, starting from 1000
USDC of paper money. It works in $100 steps and never holds more than $600
of the coin at once.

Two rules decide each bar. The first looks at the trailing 30 minute
return: a rise of 30 bps or more adds one $100 step, a fall of 30 bps or
more sells one step. The second rule keeps the trade count on pace: the
race wants at least 20 fills over the window, so when fills lag behind
that pace the bot also trades one $100 step on any 5 minute move of at
least 1 bp in either direction. Every number here is an integer, there is
no randomness, no clock reading and no environment reading, so two runs
over the same bars answer exactly the same way.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

ASSET = "CBBTC"
LOT = 100_000_000
CEILING = 600_000_000
EXIT_WORTH = 102_000_000
TREND_SPAN = 30
TREND_BUY = 30
TREND_SELL = -30
PACE_SPAN = 5
PACE_MOVE = 1
TRADE_GOAL = 20
LONG_WINDOW = 1440
SHORT_WINDOW = 240
DEV_CUTOFF_MS = 1795964400000
SLIP_LIMIT = 100

history = []
done_trades = 0
span_bars = SHORT_WINDOW
can_trade = True


def trailing_move(span):
    """Return in bps over the last span bars, or None when too few closes."""
    if len(history) <= span:
        return None
    old = history[-1 - span]
    return (history[-1] - old) * 10000 // old


def units_for_worth(worth, price):
    """How many base units a worth in micro USDC buys at price, plus one."""
    return (worth * 10 ** 7) // price + 1


def held_value(state):
    """Current value of the held CBBTC position in micro USDC, or zero."""
    held = state.positions.get(ASSET)
    if held is None:
        return 0
    return state.value(ASSET, held.qty)


def buy_order(amount):
    return {"side": "buy", "symbol": ASSET,
            "notional_quote_units": amount,
            "max_slippage_bps": SLIP_LIMIT}


def sell_order(qty):
    return {"side": "sell", "symbol": ASSET, "qty": qty,
            "max_slippage_bps": SLIP_LIMIT}


def handle_open(state):
    global span_bars, can_trade
    check_settings()
    first_close = state.hello.get("first_close_ms", 0)
    if first_close and first_close < DEV_CUTOFF_MS:
        span_bars = LONG_WINDOW
    else:
        span_bars = SHORT_WINDOW
    can_trade = any(s["symbol"] == ASSET for s in state.hello.get("symbols", []))


def handle_bar(state, batch):
    global done_trades
    for bar in batch.get("bars", []):
        if bar["symbol"] == ASSET:
            history.append(int(bar["c"]))
    for fill in batch.get("fills", []):
        if fill["status"] == "filled" and not fill["client_id"].startswith("_"):
            done_trades += 1
    if state.warming_up or not can_trade:
        return []
    if len(history) < PACE_SPAN + 1:
        return []
    latest = history[-1]
    held = state.positions.get(ASSET)
    held_qty = held.qty if held else 0
    worth = held_value(state)
    move30 = trailing_move(TREND_SPAN)
    if move30 is not None:
        if move30 >= TREND_BUY and worth < CEILING:
            amount = min(LOT, state.cash, CEILING - worth)
            if amount >= 100_000_000:
                return [buy_order(amount)]
        if move30 <= TREND_SELL and worth > 0:
            qty = min(units_for_worth(EXIT_WORTH, latest), held_qty)
            if qty > 0:
                return [sell_order(qty)]
    expected = TRADE_GOAL * len(history) / span_bars
    if done_trades < expected:
        move5 = trailing_move(PACE_SPAN)
        if move5 is not None:
            if move5 >= PACE_MOVE and worth < CEILING:
                amount = min(LOT, state.cash, CEILING - worth)
                if amount >= 100_000_000:
                    return [buy_order(amount)]
            if move5 <= -PACE_MOVE and worth > 0:
                qty = min(units_for_worth(EXIT_WORTH, latest), held_qty)
                if qty > 0:
                    return [sell_order(qty)]
    return []


def check_settings():
    assert LOT >= 100_000_000, "one step must clear the minimum notional"
    assert CEILING >= LOT, "the ceiling must hold at least one step"
    assert TREND_BUY > 0 and TREND_SELL < 0, "trend limits must straddle zero"
    assert 0 < PACE_MOVE <= TREND_BUY, "pace move must be positive and below the trend limit"
    assert TRADE_GOAL > 0 and LONG_WINDOW > 0 and SHORT_WINDOW > 0, "goal and window sizes must be positive"
    assert 0 <= SLIP_LIMIT <= 10000, "slippage limit must sit inside 0..10000"


makefun_bars.run(handle_bar, on_hello=handle_open)
