from __future__ import annotations

import argparse
import sys

from task_runner.runner import run, write_json_out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="AI Web Task Runner — parse text, automate browser (e.g. Google Calendar)"
    )
    p.add_argument(
        "--task",
        "-t",
        default="",
        help="Natural language task (if empty, read stdin)",
    )
    p.add_argument(
        "--headed",
        action="store_true",
        help="Run browser with UI (easier to debug selectors)",
    )
    p.add_argument(
        "--json-out",
        default="",
        metavar="PATH",
        help="Write run summary (task, steps, results) to this JSON file",
    )
    p.add_argument(
        "--user-data-dir",
        default="",
        metavar="PATH",
        help="Chromium profile directory (cookies/login persist between runs; use a dedicated folder)",
    )
    args = p.parse_args(argv)

    task = args.task.strip()
    if not task:
        if sys.stdin.isatty():
            print("Provide --task or pipe a task on stdin.", file=sys.stderr)
            return 2
        task = sys.stdin.read().strip()
        if not task:
            print("Empty stdin.", file=sys.stderr)
            return 2

    udd = args.user_data_dir.strip() or None
    payload = run(task, headless=not args.headed, user_data_dir=udd)

    if args.json_out:
        write_json_out(args.json_out, payload)
        print(f"Wrote {args.json_out}", file=sys.stderr)

    return 0


def cli() -> None:
    raise SystemExit(main())


if __name__ == "__main__":
    cli()
