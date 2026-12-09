"""Deterministic demo snapshot used when no CMC_API_KEY is configured (and in tests).

Values are illustrative sample figures, not live market data. MOONX is a fictional token.
"""
from __future__ import annotations

import math
import random

DEMO_ASSETS = [
    dict(symbol="BTC", name="Bitcoin", rank=1, price=91240, start=61800, mcap=1.81e12, vol24=38.2e9, vol7avg=35.1e9, ch24=1.2, ch7=3.8, vol=.028, age=5800),
    dict(symbol="ETH", name="Ethereum", rank=2, price=3180, start=2450, mcap=3.84e11, vol24=21.4e9, vol7avg=19.9e9, ch24=-0.8, ch7=5.1, vol=.036, age=3800),
    dict(symbol="USDT", name="Tether", rank=3, price=1.0, start=1.0, mcap=1.86e11, vol24=62e9, vol7avg=60e9, ch24=0.0, ch7=0.0, vol=.0004, age=4200),
    dict(symbol="XRP", name="XRP", rank=4, price=2.08, start=0.52, mcap=1.25e11, vol24=4.1e9, vol7avg=3.6e9, ch24=2.4, ch7=-1.9, vol=.045, age=4400),
    dict(symbol="BNB", name="BNB", rank=5, price=905, start=560, mcap=1.26e11, vol24=1.9e9, vol7avg=1.8e9, ch24=0.6, ch7=2.2, vol=.026, age=3400),
    dict(symbol="SOL", name="Solana", rank=6, price=142, start=145, mcap=7.8e10, vol24=4.6e9, vol7avg=4.2e9, ch24=-2.1, ch7=-6.4, vol=.048, age=2100),
    dict(symbol="DOGE", name="Dogecoin", rank=9, price=0.152, start=0.108, mcap=2.3e10, vol24=1.6e9, vol7avg=1.2e9, ch24=4.8, ch7=9.7, vol=.055, age=4400),
    dict(symbol="ADA", name="Cardano", rank=11, price=0.47, start=0.36, mcap=1.7e10, vol24=0.62e9, vol7avg=0.58e9, ch24=-1.4, ch7=-3.0, vol=.047, age=3000),
    dict(symbol="MOONX", name="MoonX (fictional demo token)", rank=2841, price=0.0041, start=0.0009, mcap=6.2e6, vol24=4.8e6, vol7avg=0.9e6, ch24=38.5, ch7=182, vol=.09, age=58, demo=True),
]
DEMO_GLOBAL = dict(mcap=3.12e12, vol24=118e9, btcDom=58.1, ch24=0.9)
DEMO_FEAR = dict(value=38, label="Fear")
DEMO_TRENDING = ["MOONX", "DOGE", "XRP"]


def bridge(start: float, end: float, days: int, vol: float, seed: int) -> list[float]:
    """Log-space Brownian bridge from start to end: a plausible but synthetic price path."""
    rnd = random.Random(seed)
    w = [0.0]
    for _ in range(days):
        w.append(w[-1] + rnd.gauss(0, 1) * vol)
    a, b = math.log(start), math.log(end)
    return [math.exp(a + (b - a) * i / days + (w[i] - i / days * w[days])) for i in range(days + 1)]


DEMO_SERIES = {
    a["symbol"]: bridge(a["start"], a["price"], min(365, a["age"]), a["vol"], 1000 + i * 77)
    for i, a in enumerate(DEMO_ASSETS)
}
