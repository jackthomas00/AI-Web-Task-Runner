from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Callable
from urllib.parse import quote, urlencode

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from task_runner.engine import BrowserEngine, with_retry


def _parse_clock_to_hm(time_expr: str) -> tuple[int, int]:
    """Map strings like '3pm', '3:30pm', '15:00' to 24h hour, minute."""
    s = time_expr.strip().lower().replace(" ", "")
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?(am|pm)?$", s)
    if not m:
        return 15, 0
    h, mi, ap = int(m.group(1)), int(m.group(2) or "0"), m.group(3) or ""
    if ap == "pm" and h != 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if not ap and h <= 23 and mi <= 59 and ":" in s:
        return h % 24, mi
    if not ap:
        if h < 12 and "pm" in time_expr.lower():
            h += 12
        elif h == 12 and "am" in time_expr.lower():
            h = 0
        elif not ap and h < 8:
            h += 12
    return h % 24, mi % 60


def _event_window_local(time_expr: str) -> tuple[datetime, datetime]:
    now = datetime.now()
    h, mi = _parse_clock_to_hm(time_expr)
    start = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    if start < now:
        start += timedelta(days=1)
    end = start + timedelta(hours=1)
    return start, end


def _template_url(title: str, start: datetime, end: datetime) -> str:
    def fmt(d: datetime) -> str:
        return d.strftime("%Y%m%dT%H%M%S")

    q = urlencode(
        {
            "action": "TEMPLATE",
            "text": title,
            "dates": f"{fmt(start)}/{fmt(end)}",
        },
        quote_via=quote,
    )
    return f"https://www.google.com/calendar/render?{q}"


def _page_suggests_not_signed_in(p: Page) -> bool:
    u = p.url.lower()
    if "accounts.google.com" in u and any(
        x in u for x in ("signin", "servicelogin", "oauth", "challenge")
    ):
        return True
    if "google.com" in u and "sorry" in u:
        return True
    return False


def create_calendar_event(
    engine: BrowserEngine,
    task: dict[str, Any],
    log: Callable[[str], None],
) -> dict[str, Any]:
    """
    Open Google Calendar's prefilled event page (template), then click Save.

    Requires an existing Google session in the browser profile (use --headed and log in once,
    or launch with a persistent context in a follow-up).
    """
    title = str(task.get("title") or "Event")
    time_expr = str(task.get("time") or "3pm")
    start, end = _event_window_local(time_expr)
    url = _template_url(title, start, end)

    log(f"calendar: title={title!r} window={start.isoformat()} – {end.isoformat()}")
    log(f"calendar: opening template URL")
    engine.open_url(url)
    engine.wait_seconds(2.0)

    p = engine.page
    if _page_suggests_not_signed_in(p):
        log(
            "calendar: Google sign-in required — use --headed to log in once, "
            "and --user-data-dir ~/.cache/task-runner-chrome (or similar) to keep the session."
        )
        return {
            "ok": False,
            "reason": "not_signed_in",
            "title": title,
            "time": time_expr,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "template_url": url,
        }

    def _click_save() -> None:
        candidates = [
            p.get_by_role("button", name=re.compile(r"^\s*save\s*$", re.I)),
            p.get_by_role("button", name=re.compile(r"save", re.I)),
            p.locator('[data-testid="save-button"]'),
        ]
        last: Exception | None = None
        for loc in candidates:
            try:
                btn = loc.first
                btn.wait_for(state="visible", timeout=5000)
                btn.click(timeout=15_000)
                return
            except PlaywrightError as e:
                last = e
                continue
        raise last or RuntimeError("Save button not found")

    log("calendar: clicking Save")
    with_retry(_click_save, retries=3, backoff_s=0.5, log=log)()
    engine.wait_seconds(1.5)

    return {
        "ok": True,
        "title": title,
        "time": time_expr,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "template_url": url,
    }
