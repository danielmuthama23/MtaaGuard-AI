"""CoinMarketCap Pro API client with a TTL cache and a demo fallback.

Every method returns MtaaGuard's normalised shapes, so agents and MCP tools never
depend on raw CMC payloads. Endpoint access depends on your CMC plan: verify each
path against https://coinmarketcap.com/api/documentation/v1/ before relying on it.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from ..config import settings
from . import demo_data

ENDPOINTS = {
    "listings": "/v1/cryptocurrency/listings/latest",
    "quotes": "/v2/cryptocurrency/quotes/latest",
    "historical": "/v2/cryptocurrency/quotes/historical",
    "global": "/v1/global-metrics/quotes/latest",
    "fear_greed": "/v3/fear-and-greed/latest",
    "trending": "/v1/cryptocurrency/trending/latest",
}


class CMCError(RuntimeError):
    """Raised when CoinMarketCap data is unavailable or malformed."""


class _TTLCache:
    def __init__(self, ttl: int):
        self.ttl, self._d = ttl, {}

    def get(self, key):
        hit = self._d.get(key)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        return None

    def set(self, key, value):
        self._d[key] = (time.monotonic(), value)


class CoinMarketCapClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, transport: httpx.BaseTransport | None = None):
        self.api_key = settings.cmc_api_key if api_key is None else api_key
        self.base_url = base_url or settings.cmc_base_url
        self.cache = _TTLCache(settings.cache_ttl_seconds)
        self._http = httpx.Client(base_url=self.base_url, timeout=15, transport=transport,
                                  headers={"X-CMC_PRO_API_KEY": self.api_key, "Accept": "application/json"})
        self.calls: list[dict[str, Any]] = []  # audit trail of upstream calls

    @property
    def live(self) -> bool:
        return bool(self.api_key)

    # ---------- low level ----------
    def _get(self, name: str, params: dict | None = None) -> dict:
        path = ENDPOINTS[name]
        key = (path, tuple(sorted((params or {}).items())))
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        t0 = time.perf_counter()
        r = self._http.get(path, params=params)
        self.calls.append({"endpoint": path, "status": r.status_code, "ms": round((time.perf_counter() - t0) * 1000)})
        if r.status_code != 200:
            msg = r.json().get("status", {}).get("error_message", r.text[:200]) if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]
            raise CMCError(f"{path} → {r.status_code}: {msg}")
        body = r.json()
        self.cache.set(key, body)
        return body

    # ---------- normalised API ----------
    def listings(self) -> list[dict]:
        if not self.live:
            return [dict(a) for a in demo_data.DEMO_ASSETS]
        data = self._get("listings", {"limit": settings.listings_limit, "convert": "USD"})["data"]
        return [self._norm(d) for d in data]

    def asset(self, symbol: str) -> dict | None:
        symbol = symbol.upper().strip()
        for a in self.listings():
            if a["symbol"] == symbol:
                return a
        if not self.live:
            return None
        body = self._get("quotes", {"symbol": symbol, "convert": "USD"})["data"].get(symbol)
        if not body:
            return None
        return self._norm(body[0] if isinstance(body, list) else body)

    def history(self, symbol: str, days: int) -> list[dict]:
        """Daily closing prices for the last `days` days: [{"t": iso, "price": float}]."""
        days = max(1, min(int(days), 365))
        symbol = symbol.upper()
        if not self.live:
            s = demo_data.DEMO_SERIES.get(symbol)
            if not s:
                raise CMCError(f"No history for {symbol}")
            s = s[-(days + 1):]
            end = datetime.now(timezone.utc)
            return [{"t": (end - timedelta(days=len(s) - 1 - i)).date().isoformat(), "price": p} for i, p in enumerate(s)]
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=days)
        body = self._get("historical", {"symbol": symbol, "time_start": start.isoformat(), "time_end": end.isoformat(),
                                        "interval": "daily", "convert": "USD"})
        data = body.get("data")
        if data is None:
            raise CMCError("Historical endpoint returned no data")
        entry = data.get(symbol) if isinstance(data, dict) and symbol in data else data
        if isinstance(entry, list):
            entry = entry[0]
        if not isinstance(entry, dict):
            raise CMCError("Historical endpoint returned an invalid payload")
        quotes = entry.get("quotes", [])
        return [{"t": q["timestamp"][:10], "price": q["quote"]["USD"]["price"]} for q in quotes]

    def global_metrics(self) -> dict:
        if not self.live:
            return dict(demo_data.DEMO_GLOBAL)
        d = self._get("global", {"convert": "USD"})["data"]
        q = d["quote"]["USD"]
        return {"mcap": q["total_market_cap"], "vol24": q["total_volume_24h"], "btcDom": round(d["btc_dominance"], 1),
                "ch24": round(q.get("total_market_cap_yesterday_percentage_change") or 0, 2)}

    def fear_greed(self) -> dict:
        if not self.live:
            return dict(demo_data.DEMO_FEAR)
        d = self._get("fear_greed")["data"]
        return {"value": int(d["value"]), "label": d["value_classification"]}

    def trending(self, limit: int = 5) -> list[str]:
        if not self.live:
            return demo_data.DEMO_TRENDING[:limit]
        try:
            return [d["symbol"] for d in self._get("trending", {"limit": limit})["data"]][:limit]
        except CMCError:
            # Trending needs a higher plan tier: fall back to biggest 24h gainers from listings.
            ranked = sorted(self.listings(), key=lambda a: a["ch24"], reverse=True)
            return [a["symbol"] for a in ranked[:limit]]

    @staticmethod
    def _norm(d: dict) -> dict:
        q = d["quote"]["USD"]
        vol24 = q.get("volume_24h") or 0
        vchg = q.get("volume_change_24h") or 0
        prev = vol24 / (1 + vchg / 100) if vchg > -100 else vol24
        added = d.get("date_added")
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(added.replace("Z", "+00:00"))).days if added else 9999
        return {"symbol": d["symbol"], "name": d["name"], "rank": d.get("cmc_rank"), "price": q.get("price") or 0,
                "mcap": q.get("market_cap") or 0, "vol24": vol24, "vol7avg": prev, "ch24": round(q.get("percent_change_24h") or 0, 2),
                "ch7": round(q.get("percent_change_7d") or 0, 2), "age": age}


_client: CoinMarketCapClient | None = None


def get_client() -> CoinMarketCapClient:
    global _client
    if _client is None:
        _client = CoinMarketCapClient()
    return _client
