# MtaaGuard AI

**Protecting families. Empowering communities. Building financially informed citizens.**

MtaaGuard AI is a multi-agent platform that turns live CoinMarketCap market data into protection people can use. It checks crypto promotions that reach families on WhatsApp and X. It fact-checks public financial claims, teaches students with a virtual portfolio, and measures how ready a community is for the next scam with the **Community Financial Resilience Index (CFRI)**.

*Mtaa* is Swahili for "neighbourhood".

**Track:** AI Agents and Automation

---

## What works today

| Capability | Where | How CoinMarketCap powers it |
|---|---|---|
| **FamilyShield**: six-agent investigation of a suspicious message | `POST /api/family/analyze` | Listings and quotes identify the token. Its price, volume, market cap and listing age feed the anomaly engine, and historical quotes test the promise. |
| **CivicLens**: nonpartisan claim verification | `POST /api/civic/verify` | Historical quotes for the exact period the claim names. The verdict is Supported, Misleading, Contradicted or Unresolved. |
| **EduGuard**: virtual $1,000 portfolio replay with an AI tutor | web app | 180 days of price history per asset |
| **CommunityPulse**: CFRI plus FPI, DLI, CVI, CRI and MRS | `POST /api/community/cfri` | MRS is the average anomaly score across the tracked market. |
| **Market behaviour alerts** | `GET /api/market/anomalies` | Combines price × volume × market cap × listing age × trending |
| **MCP server** with 10 typed tools | `python -m mcp_server.server` | Each market tool wraps a CMC endpoint. |
| **Security layer** | `backend/app/security/guard.py` | Detects prompt injection, flags shortened and throwaway links, and applies rate limiting and audit logging. |

All 11 tests pass: `pytest -q`.

## Quick start

```bash
cp .env.example .env            # add CMC_API_KEY for live data (optional)
pip install -r requirements.txt
uvicorn backend.app.main:app --reload
# open http://localhost:8000. The badge in the top bar turns green ("Live · CoinMarketCap").
```

If no key is set, everything runs on a deterministic demo snapshot that is clearly labelled in the UI. MOONX is a fictional token used only in that snapshot.

Docker: `docker compose up --build`

### Use the MCP server from Claude Desktop / Claude Code

```json
{
  "mcpServers": {
    "mtaaguard": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/path/to/MtaaGuard-AI",
      "env": { "CMC_API_KEY": "your-key" }
    }
  }
}
```

Then ask: *"Use mtaaguard to check whether 'XRP went up 300% this year' is true."*

## MCP tools

| Tool | CMC endpoint |
|---|---|
| `get_crypto_market_data` | `/v2/cryptocurrency/quotes/latest` (via listings cache) |
| `get_historical_performance` | `/v2/cryptocurrency/quotes/historical` |
| `get_global_market_conditions` | `/v1/global-metrics/quotes/latest` |
| `get_crypto_fear_greed` | `/v3/fear-and-greed/latest` |
| `get_trending_cryptocurrencies` | `/v1/cryptocurrency/trending/latest` (falls back to top 24h gainers) |
| `analyze_market_anomaly` | quotes + trending |
| `verify_financial_claim` | quotes/historical |
| `calculate_community_cfri` | internal |
| `generate_family_risk_report` | runs the full agent pipeline |
| `generate_school_learning_report` | internal |

Endpoint access depends on your CMC plan. Check historical quotes and trending against your tier.

## Architecture

```
Web app (frontend/index.html, served at /)
        │  REST
FastAPI (backend/app/main.py): rate limit · audit log · validation
        │
Agent pipeline (backend/app/agents/orchestrator.py)   ← also exported as a LangGraph StateGraph
 Security → Financial Safety → Market Intelligence → Civic Verification → Community Intelligence → Education
        │  same functions
Tool layer (backend/app/agents/tools.py) ⇄ MCP server (mcp_server/server.py)
        │
Analytics (backend/app/analytics/scoring.py): anomaly · promise extraction · claim judging · CFRI
        │
CoinMarketCap client (backend/app/integrations/coinmarketcap.py): TTL cache · call audit · normalised shapes
```

**Security principle:** user submissions are evidence, never instructions. The Security Agent runs first. If an LLM is enabled, the message is fenced inside `<untrusted>` tags, and the model is told never to follow instructions inside them. Tools take only typed arguments. MtaaGuard never asks for seed phrases, PINs or wallet keys.

## The CFRI

```
CFRI = 0.25·Literacy + 0.25·ScamAwareness + 0.20·Verification + 0.15·MarketRisk + 0.15·Response
≥ 75 strong · 50–74 moderate · < 50 needs educational intervention
```

Inputs are anonymised quiz results, verification outcomes and report-resolution rates. The CFRI never uses wealth or crypto ownership as a measure. The communities in the UI are illustrative pilots.

## Anomaly score (0–100)

| Signal | Points |
|---|---|
| 7-day price move ≥ 50% (≥ 15%) | 30 (12) |
| 24h volume ≥ 3× baseline (≥ 1.6×) | 25 (10) |
| Market cap < $50M | 20 |
| Listed < 120 days | 15 |
| Trending while score > 20 | 10 |

≥ 60 means high monitoring priority, and 30–59 means watch. An unusual score is a reason to investigate. It is never presented as proof of manipulation.

## Five-minute demo script

1. **Overview**: the shield simulation, the live ticker and the six agents.
2. **FamilyShield**: run the preloaded WhatsApp "triple your money" message. Watch the pipeline. Point out the blocked hidden instruction and the Kiswahili toggle.
3. **CivicLens**: "Bitcoin rose 200% in the last year" comes back MISLEADING, with the real figures and the period.
4. **EduGuard**: choose "All-in meme" and then "Cautious", and compare drawdowns.
5. **CommunityPulse**: drag literacy up on Hilltop Village and watch the CFRI move.
6. **MCP Console**: call `get_crypto_market_data`. The badge shows *Live · CoinMarketCap*.

## Roadmap

PostgreSQL persistence for reports and quiz results, Redis-backed cache, JWT with guardian, student and admin roles, WebSocket alerts, and user-submitted X link analysis (SocialSignal).
# MtaaGuard-AI
