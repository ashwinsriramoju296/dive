# dive (cloud-side)

`dive` is a small Python CLI for observing and acting on web pages from a
headless Linux cloud machine. It is forked from
[`lymvista/DeskDive`](https://github.com/lymvista/DeskDive); the original
Rust desktop runtime, HUD overlay, and MCP server remain in this repository
under their original licenses. The cloud CLI lives in `dive_cloud/` and needs
only the Python standard library. Playwright and Chromium are optional: when
they are available, `observe` and `act` use a real headless browser; when
they are not, `observe` uses an HTTP fallback and `act` can only open a URL.

## Install

```sh
python3 -m pip install --upgrade pip
python3 -m pip install playwright   # optional, for browser-backed observe/act
python3 -m playwright install chromium
```

Run the CLI from the repository root:

```sh
python3 ./dive --help
```

Or, in a virtual environment that has Playwright installed:

```sh
.venv/bin/python ./dive --help
```

## Commands

### `dive status`

Print machine, tool, browser, Playwright, and disk state.

```sh
python3 ./dive status
```

### `dive observe <url>`

Open a URL, take a viewport screenshot, and print a page summary.

```sh
python3 ./dive observe https://example.com/
```

Options: `--out`, `--width`, `--height`, `--timeout`, `--backend auto|playwright|http`.

### `dive act <url>`

Open a URL and optionally click, type, press a key, wait, and screenshot.

```sh
python3 ./dive act http://127.0.0.1:8765/demo.html \
  --click "#say" --type "Buffy" --into "#name" --press Enter
```

Options: `--click`, `--type`, `--into`, `--press`, `--out`, `--width`,
`--height`, `--timeout`, `--wait-ms`, `--backend`.

### `dive annotate <png>`

Draw boxes, circles, arrows, and labels on an existing PNG.

```sh
python3 ./dive annotate examples/annotate-base.png \
  --box 80,60,260,150 --circle 470,150,60 \
  --arrow 100,230,420,150 --label "90,40,Blue box" \
  --label "390,60,Red circle" --out dive-annotated.png
```

### `dive log [message]`

Append a JSONL envelope to the log and print its tail.

```sh
python3 ./dive log "checked status, observed example.com, acted on demo, annotated base" --tail 3
```

### `dive stop`

Confirm that no browser or desktop input is left running and log the stop
event.

```sh
python3 ./dive stop
```

## Real command outputs

All outputs below were produced by the commands shown above in this
repository.

### `dive status`

```json
{"session_id": "dive-32bf2eecd282472a", "seq": 8, "command_id": "cmd-14f5f1637ee9", "timestamp": "2026-12-21T01:19:02.656Z", "action": "status", "ok": true, "result": {"machine": {"hostname": "t0gc70d9vu", "platform": "Linux", "release": "4.19.0-gvisor", "machine": "x86_64", "user": "fb641bb283e8ac661965465dfc", "python": "3.12.3", "dive_version": "0.1.0", "cwd": "/workspace/chats/641bb283e8ac661965465dfc/dive", "pid": 4226, "cpu_count": 2, "loadavg": [0.0, 0.0, 0.0], "display": null, "headless_environment": true, "session_id": "dive-32bf2eecd282472a"}, "tools": {"git": "/usr/bin/git", "curl": "/usr/bin/curl", "wget": "/usr/bin/wget", "bash": "/usr/bin/bash", "chromium": null, "chromium-browser": null, "google-chrome": null, "google-chrome-stable": null, "playwright": null, "node": "/usr/local/bin/node", "npm": "/usr/local/bin/npm"}, "playwright": {"installed": true, "version": "1.66.1", "browsers_cache": "/workspace/homes/641bb283e8ac661965465dfc/.cache/ms-playwright", "browsers_cache_entries": [".links", "chromium-1260", "chromium_headless_shell-1260", "ffmpeg-1013"]}, "browsers": [{"name": "chromium-1260", "path": "/workspace/homes/641bb283e8ac661965465dfc/.cache/ms-playwright/chromium-1260/chrome-linux64/chrome", "source": "playwright-cache"}, {"name": "chromium_headless_shell-1260", "path": "/workspace/homes/641bb283e8ac661965465dfc/.cache/ms-playwright/chromium_headless_shell-1260/chrome-headless-shell-linux64/chrome-headless-shell", "source": "playwright-cache"}], "backend": {"observe_default": "playwright", "act_interactions_available": true, "note": "Without Playwright + Chromium, observe uses the HTTP fallback and act cannot click, type or press."}, "disk": {"path": "/workspace/chats/641bb283e8ac661965465dfc/dive", "total_gb": 8.02, "used_gb": 0.99, "free_gb": 7.01, "used_percent": 12.3}, "log": {"path": "dive.log", "events_before_this_one": 7}}}
```

### `dive observe https://example.com/`

```json
{"session_id": "dive-32bf2eecd282472a", "seq": 9, "command_id": "cmd-3a4391b52105", "timestamp": "2026-12-21T01:19:09.517Z", "action": "observe", "ok": true, "result": {"url": "https://example.com/", "final_url": "https://example.com/", "title": "Example Domain", "status": 200, "backend": "playwright", "screenshot": "/tmp/real-observe.png", "screenshot_kind": "viewport", "width": 1280, "height": 800, "headings": [], "links": [{"text": "Learn more", "href": "https://iana.org/help/example-domains"}], "text": "This domain is for use in documentation examples without needing permission. This is not a service; avoid relying on it for testing and monitoring purposes. هذا النطاق مُخصص للاستخدام في أمثلة التوثيق دون الحاجة إلى إذن. هذه ليست خدمة، يُرجى تجنب الاعتماد عليها لأغراض الاختبار والمراقبة. 该域名仅用于文档示例，无需获得许可。这并非一项服务，请勿将其用于测试和监控目的。 L’usage de ce domaine est réservé à des exemples de documentation, sans autorisation préalable. Il ne s’agit pas d’un service ; son utilisation à des fins de test ou de surveillance est à éviter. Данный домен предназначен для использования в примерах документации без необходимости получения предварительного разрешения. Это не сервис; не рекомендуется его использование для тестирования и мониторинга. Este dominio está destinado al uso en ejemplos de documentación sin necesidad de permiso. Esto no es un servicio; evitar utilizarlo para realizar pruebas o monitoreos. Learn more", "text_length": 911}}
```

### `dive act` (open, click, type, press, screenshot)

```json
{"session_id": "dive-32bf2eecd282472a", "seq": 10, "command_id": "cmd-a75ff90e1bbe", "timestamp": "2026-12-21T01:19:17.865Z", "action": "act", "ok": true, "result": {"url": "http://127.0.0.1:8765/demo.html", "final_url": "http://127.0.0.1:8765/demo.html", "title": "Dive Demo Page", "status": 200, "backend": "playwright", "screenshot": "/tmp/real-act.png", "screenshot_kind": "viewport", "width": 1280, "height": 800, "steps": [{"action": "open", "target": "http://127.0.0.1:8765/demo.html", "ok": true}, {"action": "click", "selector": "#say", "ok": true}, {"action": "type", "selector": "#name", "text": "Buffy", "ok": true}, {"action": "press", "key": "Enter", "ok": true}], "headings": ["Dive Demo Page"], "links": [{"text": "Example link", "href": "https://example.com/"}], "text": "Dive Demo Page This local page is used for real dive act examples. Say hello Result: Button clicked Name Key: Enter pressed for Buffy Example link", "text_length": 146}}
```

### `dive annotate examples/annotate-base.png`

```json
{"session_id": "dive-32bf2eecd282472a", "seq": 11, "command_id": "cmd-f1a5b0f92094", "timestamp": "2026-12-21T01:19:22.552Z", "action": "annotate", "ok": true, "result": {"input": "examples/annotate-base.png", "output": "/tmp/real-annotated.png", "width": 640, "height": 360, "color": "#ff3b30", "thickness": 3, "label_scale": 2, "shape_count": 4, "shapes": [{"type": "box", "x": 40, "y": 40, "width": 220, "height": 120}, {"type": "circle", "cx": 360, "cy": 120, "radius": 45}, {"type": "arrow", "from": [40, 220], "to": [300, 220]}, {"type": "label", "x": 40, "y": 180, "text": "ANNOTATED"}]}}
```

### `dive log ... --tail 3`

```text
{"session_id": "dive-b2169f7759924faf", "seq": 1, "command_id": "cmd-c9bd8fe13978", "timestamp": "2026-12-21T01:19:52.559Z", "action": "log", "ok": true, "result": {"message": "checked status, observed example.com, acted on demo, annotated base"}}
```

## Tests

```sh
python3 -m unittest discover -s tests_dive -v
```

Result: 17 tests, 0 failures, 0 errors (run time about 25 seconds, including
browser-backed tests).

## Differences and limits

- The cloud CLI is Python and standard library only. Pillow is not used; PNG
  reading, writing, and drawing are implemented in `dive_cloud/png.py`.
- Playwright and Chromium are optional. Without them, `observe` uses the HTTP
  fallback and `act` cannot click, type, or press.
- Each invocation starts one headless browser and closes it before exit, so
  `stop` reports that no browser or desktop input stays active.
- `observe` uses a viewport screenshot. Full-page capture is not implemented.
- Every command appends one JSONL envelope with `session_id`, `seq`,
  `command_id`, `timestamp`, `action`, `ok`, and `result`.
- The original DeskDive Rust code, HUD, MCP server, and desktop automation
  are unchanged and are not part of the cloud CLI.

## License

New cloud CLI code is MIT licensed; see `LICENSE`. Original DeskDive code
and notices remain under `LICENSE-MIT` and `LICENSE-APACHE`; see
`README.upstream.md`.
