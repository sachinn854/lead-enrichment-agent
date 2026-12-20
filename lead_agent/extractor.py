"""One LLM call per domain with strict JSON output and one repair retry."""
import json
import logging

from openai import (
    APIConnectionError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic import ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from lead_agent import config
from lead_agent.cost import estimate_cost
from lead_agent.schemas import CompanyIntel, Hints, UsageInfo

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a precise data-extraction assistant for B2B lead enrichment.
You receive text scraped from a company's public website and a list of
verified hints (emails and LinkedIn URLs found on the site).

Rules:
- Use ONLY the provided content. Never use outside knowledge, never guess.
- If a field is not present in the content, return null or an empty list.
- contact_emails: only emails from the VERIFIED HINTS list. Prefer generic
  role addresses (contact@, sales@, support@, hello@, info@).
- leadership: only real people named in the content with a clear role
  (founder, CEO, CTO, etc.). linkedin_url only if it appears in VERIFIED HINTS
  and clearly belongs to that person; otherwise null.
- company_overview: exactly 2 sentences describing what the company does.
- target_audience: one short phrase on who the product is built for
  (example: "Developers building backend applications").
- data_confidence_score: your honest 0.0-1.0 estimate of how complete and
  well-supported your answer is, given the content.
- Respond with a single JSON object that matches the schema. No prose, no
  markdown fences."""

REPAIR_TEMPLATE = (
    "Your previous JSON failed validation: {error}\n"
    "Return the corrected JSON object only."
)

RETRYABLE_ERRORS = (RateLimitError, APIConnectionError, InternalServerError)


def build_user_prompt(domain: str, hints: Hints, pages: list[tuple[str, str]]) -> str:
    pages_block = "".join(
        f"### PAGE: {url}\n{text}\n" for url, text in pages if text
    )
    return (
        f"DOMAIN: {domain}\n\n"
        "VERIFIED HINTS\n"
        f"emails: {json.dumps(sorted(hints.emails))}\n"
        f"linkedin_urls: {json.dumps(sorted(hints.linkedin_urls))}\n\n"
        "JSON SCHEMA\n"
        f"{json.dumps(CompanyIntel.model_json_schema())}\n\n"
        "PAGES\n"
        f"{pages_block}"
    )


@retry(
    retry=retry_if_exception_type(RETRYABLE_ERRORS),
    wait=wait_exponential(multiplier=2, min=2, max=30),
    stop=stop_after_attempt(3),
    reraise=True,
)
def _call_llm(client: OpenAI, messages: list[dict[str, str]]):
    return client.chat.completions.create(
        model=config.LLM_MODEL,
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )


def _add_usage(usage: UsageInfo, response) -> None:
    if response.usage is None:
        return
    usage.prompt_tokens += response.usage.prompt_tokens or 0
    usage.completion_tokens += response.usage.completion_tokens or 0
    usage.llm_calls += 1


def _parse(content: str | None) -> CompanyIntel:
    if not content:
        raise ValueError("empty LLM response")
    return CompanyIntel.model_validate_json(content)


def extract(
    domain: str, hints: Hints, pages: list[tuple[str, str]]
) -> tuple[CompanyIntel | None, UsageInfo, str | None]:
    usage = UsageInfo()
    if not config.LLM_API_KEY or config.LLM_API_KEY == "your_key_here":
        return None, usage, "LLM_API_KEY is not set in .env"

    client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(domain, hints, pages)},
    ]

    try:
        response = _call_llm(client, messages)
    except Exception as exc:
        logger.warning("LLM call failed for %s: %s", domain, exc)
        return None, usage, f"LLM call failed: {exc}"

    _add_usage(usage, response)
    content = response.choices[0].message.content

    try:
        intel = _parse(content)
    except (ValidationError, ValueError) as first_error:
        logger.info("LLM output invalid for %s, sending one repair retry", domain)
        repair_messages = messages + [
            {"role": "assistant", "content": content or ""},
            {"role": "user", "content": REPAIR_TEMPLATE.format(error=str(first_error)[:1_500])},
        ]
        try:
            repaired = _call_llm(client, repair_messages)
        except Exception as exc:
            logger.warning("LLM repair call failed for %s: %s", domain, exc)
            return None, usage, f"LLM repair call failed: {exc}"
        _add_usage(usage, repaired)
        try:
            intel = _parse(repaired.choices[0].message.content)
        except (ValidationError, ValueError) as second_error:
            return None, usage, f"LLM output invalid after repair: {second_error}"

    usage.estimated_cost_usd = estimate_cost(
        config.LLM_MODEL, usage.prompt_tokens, usage.completion_tokens
    )
    logger.info(
        "LLM ok for %s: calls=%d prompt_tokens=%d completion_tokens=%d cost=$%.6f",
        domain,
        usage.llm_calls,
        usage.prompt_tokens,
        usage.completion_tokens,
        usage.estimated_cost_usd,
    )
    return intel, usage, None
