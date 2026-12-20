"""Playwright wrapper: load pages, detect blocks, retry timeouts."""
import logging

from bs4 import BeautifulSoup
from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import Error as PlaywrightError
from tenacity import retry, retry_if_exception_type, stop_after_attempt

from lead_agent import config
from lead_agent.schemas import PageResult

logger = logging.getLogger(__name__)

BLOCKED_STATUS_CODES = {401, 403, 429, 503}
BLOCKED_STATUS_MAX_TEXT = 1_000
MARKER_SCAN_CHARS = 3_000
SCROLL_WAIT_MS = 1_000


def _visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def _title(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    return (soup.title.get_text(strip=True) if soup.title else "").lower()


def is_blocked(status: int | None, html: str) -> bool:
    text = _visible_text(html)
    lower_text = text.lower()
    if status in BLOCKED_STATUS_CODES and len(text) < BLOCKED_STATUS_MAX_TEXT:
        return True
    if len(text) < config.MIN_TEXT_CHARS:
        return True
    first_chars = lower_text[:MARKER_SCAN_CHARS]
    title = _title(html)
    for marker in config.BLOCK_MARKERS:
        if marker in first_chars or marker in title:
            return True
    return False


class Browser:
    """Sync Playwright Chromium session reused for the whole run."""

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None

    def __enter__(self) -> "Browser":
        self._playwright = sync_playwright().start()
        browser = self._playwright.chromium.launch(headless=True)
        self._context = browser.new_context(
            user_agent=config.USER_AGENT,
            viewport={"width": 1366, "height": 900},
        )
        self._context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("image", "media", "font")
            else route.continue_(),
        )
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._context is not None:
            self._context.browser.close()
            self._context.close()
        if self._playwright is not None:
            self._playwright.stop()
        self._context = None
        self._playwright = None

    @retry(
        retry=retry_if_exception_type(PlaywrightTimeoutError),
        stop=stop_after_attempt(2),
        reraise=True,
    )
    def _open(self, page: Page, url: str):
        return page.goto(url, wait_until="domcontentloaded", timeout=config.NAV_TIMEOUT_MS)

    def fetch(self, url: str) -> PageResult:
        if self._context is None:
            return PageResult(url=url, error="browser not started")
        page = self._context.new_page()
        try:
            response = self._open(page, url)
            try:
                page.wait_for_load_state("networkidle", timeout=config.IDLE_TIMEOUT_MS)
            except PlaywrightTimeoutError:
                pass
            try:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(SCROLL_WAIT_MS)
            except PlaywrightError:
                pass
            html = page.content()
            status = response.status if response else None
            final_url = page.url
        except PlaywrightTimeoutError:
            logger.warning("Timeout fetching %s", url)
            return PageResult(url=url, error=f"timeout after {config.NAV_TIMEOUT_MS} ms")
        except PlaywrightError as exc:
            detail = str(exc).splitlines()[0]
            logger.warning("Failed fetching %s: %s", url, detail)
            return PageResult(url=url, error=f"fetch error: {detail}")
        finally:
            page.close()

        if is_blocked(status, html):
            return PageResult(
                url=final_url,
                status_code=status,
                error=f"blocked (status {status})",
            )
        return PageResult(url=final_url, status_code=status, html=html)
