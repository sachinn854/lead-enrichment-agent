"""Optional bonus: fill missing LinkedIn URLs using a Tavily web search."""
import json
import logging
import urllib.request

from lead_agent import config
from lead_agent.harvest import normalize_linkedin
from lead_agent.schemas import Person

logger = logging.getLogger(__name__)

TAVILY_URL = "https://api.tavily.com/search"
MAX_RESULTS = 5
MAX_SEARCH_LOOKUPS = 3
SEARCH_TIMEOUT_S = 20


def _tavily_search(query: str) -> list[dict]:
    payload = json.dumps(
        {"query": query, "max_results": MAX_RESULTS, "search_depth": "basic"}
    ).encode("utf-8")
    request = urllib.request.Request(
        TAVILY_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.TAVILY_API_KEY}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=SEARCH_TIMEOUT_S) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        logger.warning("Tavily search failed for %r: %s", query, exc)
        return []
    return data.get("results", [])


def pick_linkedin(results: list[dict], person_name: str) -> str | None:
    name = " ".join(person_name.lower().split())
    for result in results:
        url = normalize_linkedin(result.get("url", ""))
        if not url or not url.startswith("https://linkedin.com/in/"):
            continue
        title = (result.get("title") or "").lower()
        if name in title:
            return url
    return None


def fill_linkedin(
    people: list[Person], company: str, max_lookups: int = MAX_SEARCH_LOOKUPS
) -> tuple[list[Person], int]:
    if not config.TAVILY_API_KEY:
        logger.warning("TAVILY_API_KEY is not set; skipping LinkedIn search")
        return people, 0

    updated: list[Person] = []
    lookups = 0
    for person in people:
        if person.linkedin_url is None and lookups < max_lookups:
            lookups += 1
            query = f"{person.name} {company} LinkedIn"
            url = pick_linkedin(_tavily_search(query), person.name)
            if url:
                logger.info("Search found LinkedIn for %s: %s", person.name, url)
                person = person.model_copy(update={"linkedin_url": url})
        updated.append(person)
    return updated, lookups
