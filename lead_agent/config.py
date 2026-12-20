"""Environment loading and constants for the lead enrichment agent."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

NAV_TIMEOUT_MS = 25_000
IDLE_TIMEOUT_MS = 8_000
MAX_SUBPAGES = 4
PAGE_CHAR_CAP = 4_000
TOTAL_CHAR_CAP = 18_000
MIN_TEXT_CHARS = 200
SLEEP_BETWEEN_DOMAINS_S = 2

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

BLOCK_MARKERS = [
    "just a moment",
    "attention required",
    "access denied",
    "captcha",
    "verify you are human",
    "are you a robot",
    "unusual traffic",
    "request blocked",
    "enable javascript and cookies",
]

# Price per 1M tokens (input, output) in USD. Edit when prices change.
PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "llama-3.3-70b-versatile": (0.59, 0.79),
}

# Subpage scoring: keyword in lowercased path -> score.
KEYWORD_SCORES: dict[str, int] = {
    "about": 10,
    "team": 10,
    "leadership": 10,
    "our-team": 10,
    "people": 10,
    "founders": 10,
    "company": 9,
    "who-we-are": 9,
    "management": 9,
    "contact": 8,
    "contact-us": 8,
    "pricing": 5,
    "plans": 5,
    "customers": 3,
    "solutions": 3,
    "product": 3,
    "platform": 3,
}

# Paths containing any of these are never selected as subpages.
EXCLUDED_KEYWORDS = [
    "blog",
    "docs",
    "changelog",
    "legal",
    "privacy",
    "terms",
    "login",
    "signup",
    "sign-up",
    "careers",
    "jobs",
    "press",
    "status",
    "support",
]

FALLBACK_PATHS = ["/about", "/team", "/company", "/contact"]
