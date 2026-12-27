#!/usr/bin/env python3
"""SOL 1h paper bot: fast/slow EMA trend with a volatility brake.

Long only. Enter when the 6-bar EMA sits above the 24-bar EMA and the
latest close confirms; size down when hourly moves get wild; leave on
a trend flip or a 3.5% drop from the best close since entry. Fully
deterministic: history comes only from the batches themselves.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "vendor"))
import makefun_bars

FAST = 6
SLOW = 24
STOP = 0.034
closes = []
peak = None


def ema(values, span):
    k = 2.0 / (span + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


def on_batch(state, batch):
    global peak
    price = state.close("SOL")
    if price is None:
        return []
    closes.append(price)
    if state.warming_up or len(closes) < SLOW:
        return []
    fast = ema(closes[-SLOW * 2:], FAST)
    slow = ema(closes[-SLOW * 2:], SLOW)
    holding = state.positions.get("SOL")
    if holding and holding.qty > 0:
        peak = price if peak is None else max(peak, price)
        if fast < slow or price < peak * (1 - STOP):
            peak = None
            return [{"side": "sell", "symbol": "SOL", "qty": holding.qty,
                     "max_slippage_bps": 150}]
        return []
    peak = None
    if fast <= slow or price < fast:
        return []
    moves = [abs(closes[i] / closes[i - 1] - 1)
             for i in range(max(1, len(closes) - 12), len(closes))]
    vol = sum(moves) / len(moves) if moves else 0.01
    frac = 0.85 if vol < 0.008 else 0.55 if vol < 0.016 else 0.30
    amount = int(state.cash * frac)
    if amount <= 0:
        return []
    return [{"side": "buy", "symbol": "SOL",
             "notional_quote_units": amount, "max_slippage_bps": 120}]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
