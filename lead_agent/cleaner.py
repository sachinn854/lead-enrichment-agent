"""Turn raw HTML into clean, capped markdown-ish text for the LLM."""
import re

from bs4 import BeautifulSoup
from markdownify import markdownify

from lead_agent import config

REMOVE_TAGS = [
    "script",
    "style",
    "svg",
    "noscript",
    "iframe",
    "nav",
    "header",
    "footer",
    "form",
    "aside",
    "template",
    "pre",
    "code",
]
BOILERPLATE_CLASS_RE = re.compile(r"cookie|consent|banner", re.IGNORECASE)
IMAGE_MD_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
EMPTY_LINK_MD_RE = re.compile(r"\[\s*\]\([^)]*\)")


def _remove_boilerplate(soup: BeautifulSoup) -> None:
    for tag in soup.find_all(True):
        if tag.attrs is None:
            continue
        tokens = " ".join(tag.get("class", [])) + " " + str(tag.get("id", ""))
        if BOILERPLATE_CLASS_RE.search(tokens):
            tag.decompose()
        elif tag.get("role") == "navigation":
            tag.decompose()


def _collapse(text: str) -> str:
    text = text.replace("\r", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def clean(html: str, max_chars: int = config.PAGE_CHAR_CAP) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    meta = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    description = meta.get("content", "").strip() if meta else ""

    for tag in soup(REMOVE_TAGS):
        tag.decompose()
    _remove_boilerplate(soup)

    body_text = markdownify(str(soup), heading_style="ATX")
    body_text = IMAGE_MD_RE.sub("", body_text)
    body_text = EMPTY_LINK_MD_RE.sub("", body_text)
    body_text = _collapse(body_text)
    parts = [part for part in (f"# {title}" if title else "", description, body_text) if part]
    return "\n\n".join(parts)[:max_chars].strip()
