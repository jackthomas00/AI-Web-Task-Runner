from __future__ import annotations

import json
from typing import Any, Callable

from task_runner.calendar_flow import create_calendar_event
from task_runner.engine import BrowserEngine
from task_runner.task_parser import parse_task


def run(
    text: str,
    *,
    headless: bool = True,
    user_data_dir: str | None = None,
    log_print: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
    Parse natural language, then run the matching automation (e.g. Google Calendar).
    """
    log = log_print or print
    parsed = parse_task(text)
    log(f"Task: {text!r}")
    log(f"Parsed: {parsed}")

    results: list[Any] = []
    with BrowserEngine(headless=headless, user_data_dir=user_data_dir, log=log) as engine:
        if parsed.get("type") == "calendar":
            log("→ create_calendar_event(...)")
            out = create_calendar_event(engine, parsed, log)
            results.append({"action": "create_calendar_event", "result": out})
            log(f"Done: {out}")
        else:
            log("No matching handler for this task (try words like 'meeting' or 'calendar').")
            results.append(
                {
                    "action": "none",
                    "result": {"ok": False, "reason": "unknown_task_type"},
                }
            )

    return {
        "task": text,
        "parsed": parsed,
        "results": results,
    }


def write_json_out(path: str, payload: dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")


# Backward-compatible name for callers / docs
run_task = run
