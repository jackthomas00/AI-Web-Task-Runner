from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Callable, ParamSpec, TypeVar
from urllib.parse import quote_plus

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright

P = ParamSpec("P")
R = TypeVar("R")


def with_retry(
    fn: Callable[P, R],
    *,
    retries: int = 3,
    backoff_s: float = 0.5,
    log: Callable[[str], None] | None = None,
) -> Callable[P, R]:
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        last: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                return fn(*args, **kwargs)
            except (PlaywrightError, TimeoutError) as e:
                last = e
                if log and attempt < retries:
                    log(f"retry {attempt}/{retries}: {e!r}")
                if attempt < retries:
                    time.sleep(backoff_s * attempt)
        assert last is not None
        raise last

    return wrapped


class BrowserEngine:
    """Sync Playwright primitives for task execution."""

    def __init__(
        self,
        *,
        headless: bool = True,
        user_data_dir: str | None = None,
        retries: int = 3,
        backoff_s: float = 0.5,
        log: Callable[[str], None] | None = None,
    ) -> None:
        self._headless = headless
        self._user_data_dir = user_data_dir
        self._retries = retries
        self._backoff_s = backoff_s
        self._log = log or (lambda _m: None)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page: Page | None = None

    def __enter__(self) -> BrowserEngine:
        self.start()
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def start(self) -> None:
        self._playwright = sync_playwright().start()
        ua = (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        viewport = {"width": 1280, "height": 720}
        if self._user_data_dir:
            Path(self._user_data_dir).mkdir(parents=True, exist_ok=True)
            self._context = self._playwright.chromium.launch_persistent_context(
                self._user_data_dir,
                headless=self._headless,
                viewport=viewport,
                user_agent=ua,
            )
            self._browser = None
            self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
        else:
            self._browser = self._playwright.chromium.launch(headless=self._headless)
            self._context = self._browser.new_context(viewport=viewport, user_agent=ua)
            self._page = self._context.new_page()
        self._page.set_default_timeout(20_000)

    def close(self) -> None:
        if self._context:
            self._context.close()
            self._context = None
        if self._browser:
            self._browser.close()
            self._browser = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None
        self._page = None

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("BrowserEngine not started; call start() or use context manager")
        return self._page

    def _retry(self, fn: Callable[[], R]) -> R:
        return with_retry(fn, retries=self._retries, backoff_s=self._backoff_s, log=self._log)()

    def open_url(self, url: str) -> None:
        def _go() -> None:
            self.page.goto(url, wait_until="domcontentloaded")

        self._retry(_go)

    def wait_seconds(self, seconds: float) -> None:
        self.page.wait_for_timeout(int(seconds * 1000))

    def search_google(self, query: str) -> None:
        q = quote_plus(query)
        self.open_url(f"https://www.google.com/search?q={q}&hl=en")

    def click_text(self, text: str, *, exact: bool = False) -> None:
        def _click() -> None:
            loc = self.page.get_by_text(text, exact=exact).first
            loc.click(timeout=15_000)

        self._retry(_click)

    def fill_selector(self, selector: str, text: str) -> None:
        def _fill() -> None:
            self.page.locator(selector).first.fill(text, timeout=15_000)

        self._retry(_fill)

    def press_key(self, key: str) -> None:
        self.page.keyboard.press(key)

    def extract_links(self, max_n: int, *, domain: str | None = None) -> list[dict[str, str]]:
        rows: list[dict[str, str]] = []
        anchors = self.page.locator("a[href]")
        count = min(anchors.count(), 200)
        for i in range(count):
            if len(rows) >= max_n:
                break
            a = anchors.nth(i)
            try:
                href = a.get_attribute("href") or ""
            except PlaywrightError:
                continue
            if not href.startswith("http"):
                continue
            if domain and domain not in href:
                continue
            try:
                text = (a.inner_text() or "").strip()
            except PlaywrightError:
                text = ""
            text = re.sub(r"\s+", " ", text)[:500]
            rows.append({"url": href, "text": text})
        return rows[:max_n]
