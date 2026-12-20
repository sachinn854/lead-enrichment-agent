"""Harvest emails and LinkedIn URLs from raw HTML (before cleaning)."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from lead_agent.schemas import Hints

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}")
LINKEDIN_PATH_RE = re.compile(r"^/(in|company)/[^/]+", re.IGNORECASE)

JUNK_DOMAINS = {"example.com", "example.org", "example.net", "domain.com", "yourdomain.com"}
JUNK_TLDS = {"png", "jpg", "jpeg", "gif", "svg", "webp", "css", "js", "ico"}


def _clean_email(raw: str) -> str | None:
    email = raw.strip().strip(".,;:()<>\"'").lower()
    if "@" not in email:
        return None
    local, domain = email.rsplit("@", 1)
    if not local or "." not in domain:
        return None
    if domain in JUNK_DOMAINS:
        return None
    if domain.rsplit(".", 1)[-1] in JUNK_TLDS:
        return None
    return email


def normalize_linkedin(url: str) -> str | None:
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if host not in ("linkedin.com", "in.linkedin.com", "uk.linkedin.com", "m.linkedin.com"):
        return None
    path = parsed.path.rstrip("/")
    if not LINKEDIN_PATH_RE.match(path):
        return None
    return f"https://{host}{path}".lower()


def harvest(html: str) -> Hints:
    emails: set[str] = set()
    linkedin: set[str] = set()
    if not html:
        return Hints()

    soup = BeautifulSoup(html, "lxml")

    for link in soup.find_all("a", href=True):
        href = link["href"].strip()
        if href.lower().startswith("mailto:"):
            cleaned = _clean_email(href[len("mailto:"):].split("?")[0])
            if cleaned:
                emails.add(cleaned)
        if "linkedin.com" in href.lower():
            normalized = normalize_linkedin(href)
            if normalized:
                linkedin.add(normalized)

    for match in EMAIL_RE.findall(soup.get_text(" ")):
        cleaned = _clean_email(match)
        if cleaned:
            emails.add(cleaned)

    return Hints(emails=emails, linkedin_urls=linkedin)
