"""MtaaGuard AI REST API. Serves the web app at / and switches it into live mode."""
from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from .agents import orchestrator, tools
from .analytics import scoring
from .config import settings
from .integrations.coinmarketcap import CMCError, get_client
from .security.guard import RateLimiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
audit = logging.getLogger("mtaaguard.audit")

app = FastAPI(title="MtaaGuard AI", version="1.0.0",
              description="Community financial intelligence on CoinMarketCap data, exposed to agents through MCP.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])
limiter = RateLimiter(settings.rate_limit_per_minute)
FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


@app.middleware("http")
async def rate_limit_and_audit(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method == "POST":
        key = request.client.host if request.client else "anon"
        if not limiter.allow(key):
            return JSONResponse({"error": "Too many requests. Try again in a minute."}, status_code=429)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        audit.info("%s %s → %s", request.method, request.url.path, response.status_code)
    return response


class TextIn(BaseModel):
    text: str = Field(min_length=3, max_length=5000)

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text must not be blank")
        return value


class ClaimIn(BaseModel):
    claim: str = Field(min_length=3, max_length=500)

    @field_validator("claim")
    @classmethod
    def claim_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("claim must not be blank")
        return value


class ToolCall(BaseModel):
    name: str
    arguments: dict = {}


@app.get("/", response_class=HTMLResponse)
def index():
    body = FRONTEND.read_text(encoding="utf-8")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>[hidden]{display:none!important}body{margin:0}</style></head><body>' + body + "</body></html>")


@app.get("/api/health")
def health():
    return {"ok": True, "cmc": get_client().live, "llm": bool(settings.openai_api_key), "tools": len(tools.REGISTRY)}


@app.get("/api/market/overview")
def market_overview():
    c = get_client()
    try:
        assets = c.listings()[:40]
        return {"assets": assets, "global": c.global_metrics(), "fear": c.fear_greed(), "trending": c.trending(5)}
    except CMCError as e:
        raise HTTPException(502, str(e))


@app.get("/api/market/history")
def market_history(symbol: str = Query(..., max_length=15), days: int = Query(30, ge=1, le=365)):
    try:
        return {"symbol": symbol.upper(), "prices": [p["price"] for p in get_client().history(symbol, days)]}
    except CMCError as e:
        raise HTTPException(502, str(e))


@app.get("/api/market/anomalies")
def anomalies():
    c = get_client()
    tr = c.trending(10)
    out = [scoring.anomaly(a, tr) for a in c.listings()]
    return {"alerts": sorted([a for a in out if a["score"] >= 30], key=lambda a: -a["score"])}


@app.post("/api/family/analyze")
def family_analyze(body: TextIn):
    return orchestrator.investigate(body.text)


@app.post("/api/civic/verify")
def civic_verify(body: ClaimIn):
    try:
        return orchestrator.verify_claim(body.claim)
    except CMCError as e:
        raise HTTPException(502, str(e))


@app.post("/api/community/cfri")
def community_cfri(indicators: dict):
    try:
        return scoring.cfri(indicators)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/mcp/tools")
def mcp_tools():
    return {"tools": [{"name": n, "description": (f.__doc__ or "").strip()} for n, f in tools.REGISTRY.items()]}


@app.post("/api/mcp/call")
def mcp_call(body: ToolCall):
    """HTTP bridge to the same tool functions the MCP server exposes (used by the web console)."""
    try:
        return {"result": tools.call(body.name, body.arguments)}
    except (KeyError, TypeError, ValueError, CMCError) as e:
        return {"error": str(e)}
