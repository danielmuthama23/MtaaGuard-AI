"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    cmc_api_key: str = os.getenv("CMC_API_KEY", "")
    cmc_base_url: str = os.getenv("CMC_BASE_URL", "https://pro-api.coinmarketcap.com")
    cache_ttl_seconds: int = int(os.getenv("CACHE_TTL_SECONDS", "60"))
    listings_limit: int = int(os.getenv("CMC_LISTINGS_LIMIT", "200"))
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "60"))

    @property
    def live(self) -> bool:
        return bool(self.cmc_api_key)


settings = Settings()
