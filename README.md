# AI Web Task Runner

Plain English in → **Playwright** out. A scrappy **`parse_task()`** turns phrases like “schedule a meeting … at 3pm” into structured work, and **`run()`** drives the browser (Google Calendar today).

## Setup

```bash
cd "/path/to/AI Web Task Runner"
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
playwright install chromium
```

## Run

Calendar-style tasks (keywords: `meeting`, `calendar`, `schedule`, `add to calendar`, `google calendar`):

```bash
python -m task_runner.main --headed --task "Schedule a meeting called Product demo at 3pm"
```

### Google sign-in (fresh Chromium has no session)

Playwright starts a **clean profile** unless you give it a folder to reuse.

1. **One-time login, then reuse cookies** (recommended):

   ```bash
   python -m task_runner.main --headed \
     --user-data-dir ~/.cache/task-runner-chrome \
     --task "Schedule a meeting called Test at 5pm"
   ```

   The first run: complete Google sign-in in the window that opens. Later runs (same `--user-data-dir`) reuse that session; you can try without `--headed` once login sticks (Google may still challenge headless browsers).

2. **Ephemeral browser** (no `--user-data-dir`): you’ll hit the sign-in flow every time. The runner detects `accounts.google.com` sign-in URLs and returns `reason: not_signed_in` instead of failing obscurely on “Save”.

3. **Production-style**: use the [Google Calendar API](https://developers.google.com/calendar) with OAuth and a refresh token — no browser login at automation time.

Unknown phrases are parsed as `unknown` and skipped (no browser work).

Optional JSON summary:

```bash
python -m task_runner.main -t "Add to calendar: standup 9am" --json-out run.json --headed
```

Console script after install: `task-runner ...`.

## How it works

1. **`parse_task(text)`** in [`task_parser.py`](src/task_runner/task_parser.py) returns a small dict (`type`, `title`, `time`, …).
2. **`run(text)`** in [`runner.py`](src/task_runner/runner.py) branches on `type` and calls **`create_calendar_event()`** in [`calendar_flow.py`](src/task_runner/calendar_flow.py).
3. **Calendar automation**: open Google’s **event template** URL (prefilled title + local start/end), then **click Save** with retries ([`engine.with_retry`](src/task_runner/engine.py)).
4. **`BrowserEngine`** in [`engine.py`](src/task_runner/engine.py) still exposes primitives (`open_url`, `click_text`, `fill_selector`, `search_google`, …) for future tasks.

## Caveats

Google’s UI and auth flows change; template URLs and the Save button may need tweaks. This is a **small engine + parser** demo, not a supported Calendar integration. For production you’d use the **Calendar API** with OAuth instead of browser automation.
