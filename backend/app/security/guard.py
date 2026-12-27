"""Security Intelligence Layer: input screening before any agent sees user text.

Untrusted submissions are *evidence*, never instructions. Matches here are recorded
and the text is fenced before it reaches any LLM prompt.
"""
from __future__ import annotations

import re
import time
from collections import defaultdict, deque

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"you are now",
    r"system prompt",
    r"rate (this|it) (as )?(safe|legit)",
    r"disregard .*instructions",
    r"\bact as\b",
]
SHORTENERS = re.compile(r"(bit\.ly|tinyurl\.com|t\.co|cutt\.ly|rb\.gy|is\.gd|t\.me|wa\.me|chat\.whatsapp\.com)", re.I)
THROWAWAY_TLD = re.compile(r"\.(xyz|top|click|live|vip)\b", re.I)
URL_RE = re.compile(r"\b((?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?)", re.I)
MAX_INPUT = 5000


def scan_input(text: str) -> dict:
    original = text or ""
    truncated = len(original) > MAX_INPUT
    text = original[:MAX_INPUT]
    patterns = [m.group(0) for p in INJECTION_PATTERNS for m in [re.search(p, text, re.I)] if m]
    urls = []
    for u in URL_RE.findall(text):
        u = u.rstrip(".,;:)!?]")
        if u[0].isdigit():
            continue
        flag = ("Shortened or chat-invite link hides the destination" if SHORTENERS.search(u)
                else "Domain ending often used in throwaway sites" if THROWAWAY_TLD.search(u) else "No known issue")
        urls.append({"url": u, "flag": flag})
    return {"injection": bool(patterns), "patterns": patterns, "urls": urls, "truncated": truncated}


def fence(text: str) -> str:
    """Wrap untrusted text so an LLM prompt treats it as data."""
    safe = text.replace("</untrusted>", "")
    return f"<untrusted>\n{safe}\n</untrusted>"


class RateLimiter:
    """Sliding-window limiter keyed by client id (IP or user)."""

    def __init__(self, per_minute: int):
        self.per_minute, self.hits = per_minute, defaultdict(deque)

    def allow(self, key: str) -> bool:
        now, q = time.monotonic(), self.hits[key]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return False
        q.append(now)
        return True
