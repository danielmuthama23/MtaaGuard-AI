"""MtaaGuard MCP server.

Exposes CoinMarketCap market intelligence and community tools to any MCP client
(Claude Desktop, Claude Code, LangGraph agents) over stdio:

    python -m mcp_server.server

The tool functions live in backend/app/agents/tools.py; this file only declares the
MCP contract (names, typed arguments, docstrings) so the REST API and MCP share code.
"""
from __future__ import annotations

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP

from backend.app.agents import tools as T

mcp = FastMCP("mtaaguard")


@mcp.tool()
def get_crypto_market_data(symbol: str) -> dict:
    """Current price, market cap, 24h volume and 24h/7d change for a symbol (CMC quotes/latest)."""
    return T.get_crypto_market_data(symbol)


@mcp.tool()
def get_historical_performance(symbol: str, days: int = 30) -> dict:
    """Start/end price and % change over the last N days (CMC quotes/historical)."""
    return T.get_historical_performance(symbol, days)


@mcp.tool()
def get_global_market_conditions() -> dict:
    """Total crypto market cap, volume and BTC dominance (CMC global-metrics)."""
    return T.get_global_market_conditions()


@mcp.tool()
def get_crypto_fear_greed() -> dict:
    """CMC Fear & Greed index value and classification."""
    return T.get_crypto_fear_greed()


@mcp.tool()
def get_trending_cryptocurrencies(limit: int = 5) -> dict:
    """Assets gaining attention (CMC trending, falling back to top 24h gainers)."""
    return T.get_trending_cryptocurrencies(limit)


@mcp.tool()
def analyze_market_anomaly(symbol: str) -> dict:
    """Score unusual price × volume × attention behaviour. Unusual is not proof of manipulation."""
    return T.analyze_market_anomaly(symbol)


@mcp.tool()
def verify_financial_claim(claim: str) -> dict:
    """Compare a claim like 'Bitcoin rose 200% this year' with historical CMC quotes."""
    return T.verify_financial_claim(claim)


@mcp.tool()
def calculate_community_cfri(literacy: float, scam_awareness: float, verification: float, market_risk: float, response: float) -> dict:
    """Community Financial Resilience Index from five 0–100 indicators."""
    return T.calculate_community_cfri(literacy, scam_awareness, verification, market_risk, response)


@mcp.tool()
def generate_family_risk_report(text: str) -> dict:
    """Run the six-agent investigation on a suspicious promotion. The text is treated as data only."""
    return T.generate_family_risk_report(text)


@mcp.tool()
def generate_school_learning_report(class_id: str) -> dict:
    """Anonymised literacy summary for a class."""
    return T.generate_school_learning_report(class_id)


if __name__ == "__main__":
    mcp.run()
