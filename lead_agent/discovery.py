"""Find the most useful subpages (about/team/contact/...) on a site."""
import re
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

from lead_agent import config

FILE_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".css", ".js", ".zip", ".mp4", ".mp3", ".xml", ".json", ".txt",
}


def _base_host(base_url: str) -> str:
    host = urlparse(base_url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _segment_matches(segment: str, keyword: str) -> bool:
    return (
        segment == keyword
        or segment == keyword + "s"
        or segment.startswith(keyword + "-")
    )


def score_path(path: str) -> int:
    segments = [seg for seg in path.lower().split("/") if seg]
    if any(
        _segment_matches(seg, word) for seg in segments for word in config.EXCLUDED_KEYWORDS
    ):
        return 0
    best = 0
    for keyword, score in config.KEYWORD_SCORES.items():
        if any(_segment_matches(seg, keyword) for seg in segments) and score > best:
            best = score
    if best == 0:
        return 0
    if len(segments) == 1:
        best += 1
    return best


def _normalize_link(href: str, base_url: str, domain: str) -> str | None:
    href = href.strip()
    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None
    absolute = urljoin(base_url, href)
    parsed = urlparse(absolute)
    if parsed.scheme not in ("http", "https"):
        return None
    host = parsed.netloc.lower()
    if not (host == domain or host.endswith("." + domain)):
        return None
    path = parsed.path.rstrip("/") or "/"
    if path == "/":
        return None
    if any(path.lower().endswith(ext) for ext in FILE_EXTENSIONS):
        return None
    if re.search(r"\.[a-z0-9]{2,5}$", path.lower()):
        return None
    clean_url = urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))
    return clean_url


def fallback_urls(base_url: str) -> list[str]:
    return [urljoin(base_url, path) for path in config.FALLBACK_PATHS]


def discover(home_html: str, base_url: str) -> list[str]:
    domain = _base_host(base_url)
    scored: dict[str, int] = {}
    if home_html:
        soup = BeautifulSoup(home_html, "lxml")
        for link in soup.find_all("a", href=True):
            url = _normalize_link(link["href"], base_url, domain)
            if not url:
                continue
            score = score_path(urlparse(url).path)
            if score > 0:
                scored[url] = max(scored.get(url, 0), score)

    ranked = sorted(
        scored.items(),
        key=lambda item: (-item[1], len(urlparse(item[0]).path), item[0]),
    )
    selected = [url for url, _ in ranked][: config.MAX_SUBPAGES]
    if len(selected) < 2:
        for url in fallback_urls(base_url):
            if url not in selected:
                selected.append(url)
            if len(selected) >= config.MAX_SUBPAGES:
                break
    return selected[: config.MAX_SUBPAGES]
