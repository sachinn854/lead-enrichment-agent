"""Orchestrate the full pipeline for one domain and for the whole run."""
import logging
import time
from datetime import datetime, timezone

from lead_agent import config
from lead_agent.cleaner import clean
from lead_agent.discovery import discover
from lead_agent.extractor import extract
from lead_agent.fetcher import Browser
from lead_agent.grounding import blend_confidence, ground
from lead_agent.harvest import harvest
from lead_agent.schemas import DomainResult, Hints, PageResult, RunOutput, UsageInfo
from lead_agent.search import fill_linkedin

logger = logging.getLogger(__name__)


def _clean_domain(domain: str) -> str:
    value = domain.strip().lower()
    value = value.removeprefix("https://").removeprefix("http://")
    return value.strip("/")


def _fetch_home(browser: Browser, domain: str) -> tuple[PageResult | None, list[str]]:
    candidates = [f"https://{domain}"]
    if not domain.startswith("www."):
        candidates.append(f"https://www.{domain}")
    errors: list[str] = []
    for url in candidates:
        result = browser.fetch(url)
        if result.error is None:
            return result, errors
        errors.append(f"{url}: {result.error}")
        logger.info("Homepage attempt failed for %s: %s", url, result.error)
    return None, errors


def _cap_pages(pages: list[tuple[str, str]]) -> list[tuple[str, str]]:
    capped: list[tuple[str, str]] = []
    remaining = config.TOTAL_CHAR_CAP
    for url, text in pages:
        if remaining <= 0:
            break
        snippet = text[: min(config.PAGE_CHAR_CAP, remaining)]
        if snippet:
            capped.append((url, snippet))
            remaining -= len(snippet)
    return capped


def decide_status(result: DomainResult) -> str:
    fields_filled = all(
        [
            result.company_overview,
            result.target_audience,
            result.contact_emails,
            result.leadership,
        ]
    )
    if result.pages_failed:
        return "partial"
    return "ok" if fields_filled else "partial"


def run_domain(domain: str, browser: Browser, enable_search: bool = False) -> DomainResult:
    clean_domain = _clean_domain(domain)
    result = DomainResult(domain=clean_domain, status="failed")
    try:
        home, home_errors = _fetch_home(browser, clean_domain)
        if home is None:
            result.errors.extend(home_errors)
            logger.info("Domain %s failed: homepage unreachable", clean_domain)
            return result

        result.pages_fetched.append(home.url)
        hints = harvest(home.html)
        subpage_urls = discover(home.html, home.url)

        page_htmls: list[tuple[str, str]] = [(home.url, home.html)]
        for url in subpage_urls:
            sub = browser.fetch(url)
            if sub.error is not None:
                result.pages_failed.append(f"{url}: {sub.error}")
                result.errors.append(f"{url}: {sub.error}")
                logger.info("Skipping subpage %s: %s", url, sub.error)
                continue
            result.pages_fetched.append(sub.url)
            page_htmls.append((sub.url, sub.html))
            more = harvest(sub.html)
            hints.emails |= more.emails
            hints.linkedin_urls |= more.linkedin_urls

        pages = _cap_pages([(url, clean(html)) for url, html in page_htmls])
        page_texts = [text for _, text in pages]

        intel, usage, llm_error = extract(clean_domain, hints, pages)
        result.usage = usage
        if intel is None:
            result.errors.append(llm_error or "LLM extraction failed")
            result.contact_emails = sorted(hints.emails)
            logger.info("Domain %s failed at LLM step: %s", clean_domain, llm_error)
            return result

        grounded = ground(intel, hints, page_texts)
        pages_total = len(page_htmls) + len(result.pages_failed)
        result.company_overview = grounded.company_overview
        result.target_audience = grounded.target_audience
        result.contact_emails = grounded.contact_emails
        result.leadership = grounded.leadership
        if enable_search and result.leadership:
            company = clean_domain.split(".")[0]
            result.leadership, lookups = fill_linkedin(result.leadership, company)
            logger.info("Search made %d LinkedIn lookups for %s", lookups, clean_domain)
        final_intel = grounded.model_copy(update={"leadership": result.leadership})
        result.data_confidence_score = blend_confidence(
            intel.data_confidence_score, final_intel, len(result.pages_fetched), pages_total
        )
        result.status = decide_status(result)
        logger.info(
            "Domain %s done: status=%s pages_ok=%d pages_failed=%d confidence=%.2f",
            clean_domain,
            result.status,
            len(result.pages_fetched),
            len(result.pages_failed),
            result.data_confidence_score,
        )
        return result
    except Exception as exc:
        logger.exception("Unexpected error for %s", clean_domain)
        result.status = "failed"
        result.errors.append(f"unexpected error: {exc}")
        return result


def run_all(domains: list[str], enable_search: bool = False) -> RunOutput:
    results: list[DomainResult] = []
    with Browser() as browser:
        for index, domain in enumerate(domains):
            if index > 0:
                time.sleep(config.SLEEP_BETWEEN_DOMAINS_S)
            logger.info("Processing domain %s", domain)
            results.append(run_domain(domain, browser, enable_search))

    totals = UsageInfo(
        prompt_tokens=sum(r.usage.prompt_tokens for r in results),
        completion_tokens=sum(r.usage.completion_tokens for r in results),
        llm_calls=sum(r.usage.llm_calls for r in results),
        estimated_cost_usd=round(sum(r.usage.estimated_cost_usd for r in results), 6),
    )
    return RunOutput(
        generated_at=datetime.now(timezone.utc).isoformat(),
        model=config.LLM_MODEL,
        results=results,
        totals=totals,
    )
