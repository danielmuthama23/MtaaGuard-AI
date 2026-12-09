"""The ten MtaaGuard tools. The MCP server and the REST API both call these, so
agents, judges and the web UI all exercise the same code path.
"""
from __future__ import annotations

from typing import Any, Callable

from ..analytics import scoring
from ..integrations.coinmarketcap import CMCError, get_client


def _asset(symbol: str) -> dict:
    a = get_client().asset(symbol)
    if not a:
        raise CMCError(f"Unknown symbol: {symbol}")
    return a


def get_crypto_market_data(symbol: str) -> dict:
    a = _asset(symbol)
    return {"symbol": a["symbol"], "name": a["name"], "cmc_rank": a["rank"],
            "quote": {"USD": {"price": a["price"], "market_cap": a["mcap"], "volume_24h": a["vol24"],
                              "percent_change_24h": a["ch24"], "percent_change_7d": a["ch7"]}}}


def get_historical_performance(symbol: str, days: int = 30) -> dict:
    h = get_client().history(symbol, days)
    if len(h) < 2:
        raise CMCError("Not enough history returned")
    s, e = h[0]["price"], h[-1]["price"]
    return {"symbol": symbol.upper(), "days": days, "start_date": h[0]["t"], "end_date": h[-1]["t"],
            "start_price": s, "end_price": e, "change_pct": round((e / s - 1) * 100, 2), "points": len(h)}


def get_global_market_conditions() -> dict:
    g = get_client().global_metrics()
    return {"total_market_cap": g["mcap"], "total_volume_24h": g["vol24"], "btc_dominance": g["btcDom"], "market_cap_change_24h": g["ch24"]}


def get_crypto_fear_greed() -> dict:
    f = get_client().fear_greed()
    return {"value": f["value"], "value_classification": f["label"]}


def get_trending_cryptocurrencies(limit: int = 5) -> dict:
    c = get_client()
    out = []
    for s in c.trending(limit):
        a = c.asset(s)
        out.append({"symbol": s, "name": a["name"] if a else s, "percent_change_24h": a["ch24"] if a else None})
    return {"trending": out}


def analyze_market_anomaly(symbol: str) -> dict:
    r = scoring.anomaly(_asset(symbol), get_client().trending(10))
    return {"symbol": r["symbol"], "anomaly_score": r["score"], "classification": r["level"], "signals": r["flags"],
            "note": "Unusual activity is a reason to investigate, not proof of manipulation."}


def verify_financial_claim(claim: str) -> dict:
    from .orchestrator import verify_claim  # local import avoids a cycle
    r = verify_claim(claim)
    r.pop("series", None)
    return r


def calculate_community_cfri(literacy: float, scam_awareness: float, verification: float, market_risk: float, response: float) -> dict:
    return scoring.cfri(dict(literacy=literacy, scam_awareness=scam_awareness, verification=verification,
                             market_risk=market_risk, response=response))


def generate_family_risk_report(text: str) -> dict:
    from .orchestrator import investigate
    r = investigate(text)
    return {"risk_score": r["risk_score"], "risk_level": r["risk_level"], "asset": r["asset"],
            "indicators": [i["label"] for i in r["indicators"]], "unverified": r["unverified"],
            "explanation": r["explanation"]["en"], "agents": [t["tool"] for t in r["trace"]]}


def generate_school_learning_report(class_id: str) -> dict:
    # In production this aggregates anonymised quiz rows from PostgreSQL.
    return {"class_id": class_id, "students": 34, "quiz_completion": 0.82, "avg_quiz_score": 0.74, "dli": 71,
            "top_gap": "Understanding market capitalisation", "recommended_lesson": "How small caps get pumped",
            "note": "Sample aggregate; connect the database to report real classes."}


REGISTRY: dict[str, Callable[..., Any]] = {f.__name__: f for f in [
    get_crypto_market_data, get_historical_performance, get_global_market_conditions, get_crypto_fear_greed,
    get_trending_cryptocurrencies, analyze_market_anomaly, verify_financial_claim, calculate_community_cfri,
    generate_family_risk_report, generate_school_learning_report]}


def call(name: str, arguments: dict | None) -> Any:
    fn = REGISTRY.get(name)
    if fn is None:
        raise KeyError(f"Unknown tool: {name}")
    return fn(**(arguments or {}))
