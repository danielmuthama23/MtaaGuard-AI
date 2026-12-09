"""Market anomaly engine, promotion risk extraction, claim verification and CFRI.

Pure functions: easy to test, and the same numbers the agents quote.
"""
from __future__ import annotations

import math
import re

# ---------------------------------------------------------------- anomaly

def anomaly(a: dict, trending: list[str] | None = None) -> dict:
    """Combine price, volume, size, listing age and attention into a 0–100 monitoring score.

    Unusual activity is a reason to investigate, never proof of manipulation.
    """
    flags, score = [], 0
    vr = a["vol24"] / a["vol7avg"] if a.get("vol7avg") else 1.0
    ch7 = a.get("ch7", 0)
    if abs(ch7) >= 50:
        flags.append(f"Price moved {ch7:+.0f}% in 7 days"); score += 30
    elif abs(ch7) >= 15:
        flags.append(f"Price moved {ch7:+.0f}% in 7 days"); score += 12
    if vr >= 3:
        flags.append(f"24h volume is {vr:.1f}× its baseline"); score += 25
    elif vr >= 1.6:
        flags.append(f"24h volume is {vr:.1f}× its baseline"); score += 10
    if a.get("mcap", 0) < 5e7:
        flags.append(f"Small market cap (${a.get('mcap', 0) / 1e6:.2f}M) is easy to move"); score += 20
    if a.get("age", 9999) < 120:
        flags.append(f"Listed only {a['age']} days ago"); score += 15
    if trending and a["symbol"] in trending and score > 20:
        flags.append("Trending in community discussion while price spikes"); score += 10
    score = min(100, score)
    level = "High monitoring priority" if score >= 60 else "Watch" if score >= 30 else "Normal"
    return {"symbol": a["symbol"], "score": score, "level": level, "flags": flags, "volume_ratio": round(vr, 2)}

# ---------------------------------------------------------------- promotions

_MONEY = re.compile(r"(?:KES|KSH|USD|\$|Ksh\.?)\s?([\d,]+(?:\.\d+)?)", re.I)
_PCT = re.compile(r"(\d{2,5})\s?%")
_TIME = re.compile(r"(\d+)\s?(hours?|hrs?|days?|weeks?|months?)", re.I)
SIGNALS = [
    (r"guarantee|risk[- ]?free|no risk|100% safe|sure profit", "Guaranteed-return language", 18, "Real investments can always lose value"),
    (r"only \d+ (slots|spots|places)|today only|limited|hurry|last chance|act now|before midnight", "Urgency pressure", 10, "Deadlines stop people from checking"),
    (r"m-?pesa|paybill|till (no|number)|send (money|to)|07\d{2}|deposit to", "Payment to a personal mobile-money number", 15, "Exchanges never collect through a private number"),
    (r"refer|invite \d+|recruit|bring (friends|people|\d+ friends)|downline|team bonus", "Pays for recruiting others", 12, "A common sign of a pyramid structure"),
    (r"next bitcoin|1000x|100x|to the moon|millionaire", "Hype comparison", 6, "Comparisons to past winners are not evidence"),
]


def extract_promise(text: str) -> dict:
    mult = days = None
    money = [float(m.replace(",", "")) for m in _MONEY.findall(text)]
    if len(money) >= 2 and money[1] > money[0]:
        mult = money[1] / money[0]
    if mult is None and (m := _PCT.search(text)):
        mult = 1 + float(m.group(1)) / 100
    if mult is None and re.search(r"\bdouble\b", text, re.I):
        mult = 2.0
    if mult is None and re.search(r"\btriple\b", text, re.I):
        mult = 3.0
    if m := _TIME.search(text):
        n, u = int(m.group(1)), m.group(2).lower()
        days = n / 24 if u.startswith("h") else n * 7 if u.startswith("w") else n * 30 if u.startswith("m") else n
    daily = annual = None
    if mult and days:
        daily = (mult ** (1 / days) - 1) * 100
        try:
            annual = (mult ** (365 / days) - 1) * 100
        except OverflowError:
            annual = float("inf")
    return {"multiplier": mult, "days": days, "daily_pct": daily, "annual_pct": annual}


def promo_indicators(text: str, promise: dict) -> list[dict]:
    out = []
    if promise["multiplier"] and promise["days"]:
        ann = promise["annual_pct"]
        w = 28 if not math.isfinite(ann) else max(8, min(28, round(math.log10(ann + 1) * 4)))
        out.append({"label": f"Promises {promise['multiplier']:.1f}× in {round(promise['days'])} days", "w": w,
                    "detail": f"Needs {promise['daily_pct']:.1f}% growth every day"})
    for pat, label, w, detail in SIGNALS:
        if re.search(pat, text, re.I):
            out.append({"label": label, "w": w, "detail": detail})
    return out

# ---------------------------------------------------------------- claims

def parse_claim(text: str) -> dict:
    direction = -1 if re.search(r"(fell|drop|down|lost|crash|declin|decreas)", text, re.I) else 1
    pct = None
    if m := re.search(r"(\d+(?:\.\d+)?)\s?%", text):
        pct = float(m.group(1))
    elif m := re.search(r"(\d+(?:\.\d+)?)\s?(x|times)", text, re.I):
        pct = (float(m.group(1)) - 1) * 100
    days = 365
    if m := re.search(r"(\d+)?\s?(day|week|month|year)s?", text, re.I):
        n, u = int(m.group(1) or 1), m.group(2).lower()
        days = {"day": n, "week": n * 7, "month": n * 30, "year": n * 365}[u]
    if re.search(r"this year|past year|last year|12 months", text, re.I):
        days = 365
    return {"direction": direction, "pct": None if pct is None else pct * direction, "days": min(days, 365)}


def judge_claim(claimed_pct: float, actual_pct: float) -> tuple[str, float]:
    gap = claimed_pct - actual_pct
    tol = max(5.0, abs(actual_pct) * 0.15)
    if abs(gap) <= tol:
        return "Supported", gap
    if math.copysign(1, claimed_pct) != math.copysign(1, actual_pct) and abs(actual_pct) > 2:
        return "Contradicted", gap
    return "Misleading", gap

# ---------------------------------------------------------------- CFRI

CFRI_WEIGHTS = {"literacy": .25, "scam_awareness": .25, "verification": .20, "market_risk": .15, "response": .15}


def cfri(indicators: dict) -> dict:
    """Community Financial Resilience Index (0–100). Each indicator is a 0–100 score."""
    missing = set(CFRI_WEIGHTS) - set(indicators)
    if missing:
        raise ValueError(f"Missing indicators: {sorted(missing)}")
    for k in CFRI_WEIGHTS:
        v = float(indicators[k])
        if not 0 <= v <= 100:
            raise ValueError(f"{k} must be between 0 and 100")
    value = round(sum(CFRI_WEIGHTS[k] * float(indicators[k]) for k in CFRI_WEIGHTS))
    label = "Strong preparedness" if value >= 75 else "Moderate preparedness" if value >= 50 else "Needs educational intervention"
    return {"cfri": value, "interpretation": label, "weights": CFRI_WEIGHTS}
