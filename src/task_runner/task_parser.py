from __future__ import annotations

import re
from typing import Any


def _extract_title(text: str) -> str | None:
    q = re.search(r'["\']([^"\']+)["\']', text)
    if q:
        return q.group(1).strip()
    m = re.search(
        r"\b(?:called|titled|named)\s+(.+?)(?=\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?|\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|[.!?]|\n|$)",
        text,
        flags=re.I,
    )
    if m:
        return m.group(1).strip().rstrip(" ,.")
    m = re.search(
        r"\bmeeting\s+(?:about|on|for)\s+(.+?)(?=\s+at\s+\d{1,2}|\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|[.!?]|\n|$)",
        text,
        flags=re.I,
    )
    if m:
        return m.group(1).strip().rstrip(" ,.")
    return None


def _extract_time(text: str) -> str | None:
    m = re.search(
        r"\b(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b",
        text,
        flags=re.I,
    )
    if m:
        return re.sub(r"\s+", "", m.group(1).lower())
    m = re.search(r"\b(\d{1,2}:\d{2})\b", text)
    if m:
        return m.group(1)
    return None


def parse_task(text: str) -> dict[str, Any]:
    """
    Scrappy rule-based parser: calendar-ish phrases become a structured task.
    """
    raw = text.strip()
    if not raw:
        return {"type": "unknown", "raw": raw}

    low = raw.lower()
    if any(k in low for k in ("meeting", "calendar", "schedule an event", "schedule a", "add to calendar", "google calendar")):
        return {
            "type": "calendar",
            "title": _extract_title(raw) or "Demo",
            "time": _extract_time(raw) or "3pm",
            "raw": raw,
        }

    return {"type": "unknown", "raw": raw}
