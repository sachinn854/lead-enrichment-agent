"""Verify LLM output against scraped data and blend the confidence score."""
from lead_agent.harvest import normalize_linkedin
from lead_agent.schemas import CompanyIntel, Hints, Person

GENERIC_ROLE_PREFIXES = ("contact", "sales", "support", "hello", "info")
MAX_PEOPLE = 8


def _email_sort_key(email: str) -> tuple[int, str]:
    local = email.split("@", 1)[0].lower()
    is_generic = local in GENERIC_ROLE_PREFIXES
    return (0 if is_generic else 1, email.lower())


def ground(intel: CompanyIntel, hints: Hints, page_texts: list[str]) -> CompanyIntel:
    hint_emails = {email.lower() for email in hints.emails}
    emails = {email.strip().lower() for email in intel.contact_emails}
    kept_emails = sorted((e for e in emails if e in hint_emails), key=_email_sort_key)

    hint_links = {
        normalized
        for url in hints.linkedin_urls
        if (normalized := normalize_linkedin(url)) is not None
    }
    scraped_text = "\n".join(page_texts).lower()
    kept_people: list[Person] = []
    seen_names: set[str] = set()
    for person in intel.leadership:
        name_key = person.name.strip().lower()
        if not name_key or name_key in seen_names:
            continue
        if name_key not in scraped_text:
            continue
        linkedin = None
        if person.linkedin_url:
            normalized = normalize_linkedin(person.linkedin_url)
            if normalized and normalized in hint_links:
                linkedin = normalized
        kept_people.append(
            Person(name=person.name.strip(), title=person.title, linkedin_url=linkedin)
        )
        seen_names.add(name_key)
        if len(kept_people) >= MAX_PEOPLE:
            break

    return CompanyIntel(
        company_overview=intel.company_overview,
        target_audience=intel.target_audience,
        contact_emails=kept_emails,
        leadership=kept_people,
        data_confidence_score=intel.data_confidence_score,
    )


def completeness(intel: CompanyIntel, pages_ok: int, pages_total: int) -> float:
    score = 0.0
    if intel.company_overview:
        score += 0.30
    if intel.target_audience:
        score += 0.20
    if intel.contact_emails:
        score += 0.15
    if intel.leadership:
        score += 0.25
    if any(person.linkedin_url for person in intel.leadership):
        score += 0.10
    page_factor = min(1.0, pages_ok / 3) if pages_total else 0.0
    return score * (0.5 + 0.5 * page_factor)


def blend_confidence(
    llm_score: float, grounded_intel: CompanyIntel, pages_ok: int, pages_total: int
) -> float:
    comp = completeness(grounded_intel, pages_ok, pages_total)
    final = 0.4 * llm_score + 0.6 * comp
    return min(1.0, max(0.0, round(final, 2)))
