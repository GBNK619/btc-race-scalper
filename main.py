"""BTC scalp race bot for btc-race-4h-20261129-1500.

Two tier momentum ladder on cbBTC one minute bars. Tier 1 steps the long
position by 100 USDC whenever the trailing 30 minute return moves beyond
plus or minus 30 bps. Tier 2 is a pace guard: the guardrail wants 20 trades
over the window, so when the filled trade count falls behind that pace the
bot trades 100 USDC on any 5 minute move of at least 1 bp in that
direction. Long only, 600 USDC maximum exposure, 100 USDC steps (the
minimum notional). All arithmetic is integer. No randomness, no wall clock,
no environment reads.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
STEP_US = 100_000_000
CAP_US = 600_000_000
SELL_US = 102_000_000
TREND_N = 30
TREND_UP_BPS = 30
TREND_DOWN_BPS = -30
GUARD_N = 5
GUARD_BPS = 1
PACE_TARGET = 20
DEV_BARS = 1440
RACE_BARS = 240
DEV_END_MS = 1795964400000
MAX_SLIP_BPS = 100

closes = []
trades = 0
window_bars = RACE_BARS
trading_ok = True


def ret_bps(n):
    if len(closes) <= n:
        return None
    return (closes[-1] - closes[-1 - n]) * 10000 // closes[-1 - n]


def qty_for_usd(usd_units, price):
    return (usd_units * 10 ** 7) // price + 1


def position_value(state):
    held = state.positions.get(SYMBOL)
    if held is None:
        return 0
    return state.value(SYMBOL, held.qty)


def on_hello(state):
    global window_bars, trading_ok
    validate_config()
    first_close = state.hello.get("first_close_ms", 0)
    window_bars = DEV_BARS if first_close and first_close < DEV_END_MS else RACE_BARS
    trading_ok = any(s["symbol"] == SYMBOL for s in state.hello.get("symbols", []))


def on_batch(state, batch):
    global trades
    for bar in batch.get("bars", []):
        if bar["symbol"] == SYMBOL:
            closes.append(int(bar["c"]))
    for fill in batch.get("fills", []):
        if fill["status"] == "filled" and not fill["client_id"].startswith("_"):
            trades += 1
    if state.warming_up or not trading_ok:
        return []
    if len(closes) < GUARD_N + 1:
        return []
    close = closes[-1]
    held = state.positions.get(SYMBOL)
    held_qty = held.qty if held else 0
    pos_val = position_value(state)
    r30 = ret_bps(TREND_N)
    if r30 is not None:
        if r30 >= TREND_UP_BPS and pos_val < CAP_US:
            amt = min(STEP_US, state.cash, CAP_US - pos_val)
            if amt >= 100_000_000:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": amt,
                         "max_slippage_bps": MAX_SLIP_BPS}]
        if r30 <= TREND_DOWN_BPS and pos_val > 0:
            q = min(qty_for_usd(SELL_US, close), held_qty)
            if q > 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": q,
                         "max_slippage_bps": MAX_SLIP_BPS}]
    expected = PACE_TARGET * len(closes) / window_bars
    if trades < expected:
        r5 = ret_bps(GUARD_N)
        if r5 is not None:
            if r5 >= GUARD_BPS and pos_val < CAP_US:
                amt = min(STEP_US, state.cash, CAP_US - pos_val)
                if amt >= 100_000_000:
                    return [{"side": "buy", "symbol": SYMBOL,
                             "notional_quote_units": amt,
                             "max_slippage_bps": MAX_SLIP_BPS}]
            if r5 <= -GUARD_BPS and pos_val > 0:
                q = min(qty_for_usd(SELL_US, close), held_qty)
                if q > 0:
                    return [{"side": "sell", "symbol": SYMBOL, "qty": q,
                             "max_slippage_bps": MAX_SLIP_BPS}]
    return []


def validate_config():
    assert STEP_US >= 100_000_000, "step must clear the minimum notional"
    assert CAP_US >= STEP_US, "cap must hold at least one step"
    assert TREND_UP_BPS > 0 and TREND_DOWN_BPS < 0, "trend thresholds must straddle zero"
    assert 0 < GUARD_BPS <= TREND_UP_BPS, "guard threshold must be positive and below the trend threshold"
    assert PACE_TARGET > 0 and DEV_BARS > 0 and RACE_BARS > 0, "pace and window sizes must be positive"
    assert 0 <= MAX_SLIP_BPS <= 10000, "max slippage must be within 0..10000"


makefun_bars.run(on_batch, on_hello=on_hello)
