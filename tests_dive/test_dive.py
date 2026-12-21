"""Tests for the cloud-side dive CLI.

Run from the repository root:
    python3 -m unittest discover -s tests_dive -v

The tests use only the standard library and a local HTTP server.  Browser tests
use Playwright + Chromium when they are installed; they are skipped otherwise.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from dive_cloud.png import PNGError, Canvas, parse_color, read_png  # noqa: E402
from dive_cloud.web import discover_browsers, playwright_installed  # noqa: E402

PAGES = {
    "/": """<!doctype html>
<html><head><meta charset="utf-8"><title>Dive Test Page</title></head>
<body>
<h1>Dive Test Page</h1>
<p>Hello from the local test server.</p>
<a href="/second">Second page</a>
<button id="btn" type="button"
  onclick="document.getElementById('out').textContent='clicked'">Click me</button>
<label for="name">Name</label>
<input id="name" placeholder="name">
<div id="out">not-clicked</div>
<div id="keyout">no-key</div>
<script>
document.getElementById('name').addEventListener('keydown', function (e) {
  if (e.key === 'Enter') {
    document.getElementById('keyout').textContent = 'enter:' + e.target.value;
  }
});
</script>
</body></html>""",
    "/second": """<!doctype html>
<html><head><meta charset="utf-8"><title>Second Page</title></head>
<body><h1>Second Page</h1><p>You moved to the second page.</p></body></html>""",
}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        body = PAGES.get(path)
        if body is None:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"not found")
            return
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):  # noqa: A002
        pass


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class DiveCLITestBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dive-test-")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *args: str, cwd: Path | None = None, env_extra: dict | None = None):
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        return subprocess.run(
            [sys.executable, str(REPO / "dive"), *args],
            cwd=str(cwd or self.tmp),
            env=env,
            text=True,
            capture_output=True,
            timeout=120,
        )

    def stdout_envelope(self, proc) -> dict:
        self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}")
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, msg=f"expected one JSON line, got: {proc.stdout!r}")
        return json.loads(lines[0])

    def failed_envelope(self, proc) -> dict:
        self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}")
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, msg=f"expected one JSON line, got: {proc.stdout!r}")
        envelope = json.loads(lines[0])
        self.assertFalse(envelope["ok"])
        self.assertTrue(envelope["error"])
        self.assertTrue(proc.stderr.strip())
        return envelope

    def assert_envelope_shape(self, envelope: dict, action: str, seq: int | None = None):
        self.assertEqual(envelope["action"], action)
        self.assertTrue(envelope["ok"], msg=f"envelope not ok: {envelope}")
        self.assertRegex(envelope["session_id"], r"^dive-[0-9a-f]{16}$|^[A-Za-z0-9_.:-]+$")
        self.assertTrue(envelope["command_id"].startswith("cmd-"))
        self.assertEqual(len(envelope["command_id"]), 16)
        self.assertTrue(envelope["timestamp"].endswith("Z"))
        parsed = datetime.fromisoformat(envelope["timestamp"].replace("Z", "+00:00"))
        self.assertIsNotNone(parsed.tzinfo)
        if seq is not None:
            self.assertEqual(envelope["seq"], seq)
        self.assertIsInstance(envelope["result"], dict)

    def assert_png(self, path: Path, width: int | None = None, height: int | None = None) -> tuple[int, int]:
        self.assertTrue(path.is_file(), msg=f"missing PNG: {path}")
        self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        actual_width, actual_height, pixels = read_png(path)
        self.assertEqual(len(pixels), actual_width * actual_height * 3)
        if width is not None:
            self.assertEqual(actual_width, width)
        if height is not None:
            self.assertEqual(actual_height, height)
        return actual_width, actual_height


class TestObserve(DiveCLITestBase):
    def test_observe_http_fallback_writes_card_summary_and_log(self):
        out = self.tmp / "observe.png"
        proc = self.run_cli(
            "observe",
            self.base_url + "/",
            "--backend",
            "http",
            "--out",
            str(out),
            "--width",
            "960",
            "--height",
            "640",
        )
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "observe", seq=1)
        result = envelope["result"]
        self.assertEqual(result["backend"], "http")
        self.assertEqual(result["screenshot_kind"], "summary_card")
        self.assertEqual(result["screenshot"], str(out))
        self.assertEqual(result["title"], "Dive Test Page")
        self.assertEqual(result["status"], 200)
        self.assertIn("Dive Test Page", result["headings"])
        self.assertIn("Hello from the local test server.", result["text"])
        self.assertTrue(result["note"].startswith("HTTP fallback:"))
        self.assertTrue(any(link["href"].endswith("/second") for link in result["links"]))
        self.assertEqual(result["width"], 960)
        self.assertEqual(result["height"], 640)
        self.assert_png(out, 960, 640)
        _, _, pixels = read_png(out)
        self.assertGreater(len(set(zip(pixels[0::3], pixels[1::3], pixels[2::3]))), 3)

        log_lines = _read_jsonl(self.tmp / "dive.log")
        self.assertEqual(log_lines, [envelope])
        self.assertTrue((self.tmp / ".dive_session.json").is_file())

        second = self.run_cli(
            "observe",
            self.base_url + "/second",
            "--backend",
            "http",
            "--out",
            str(self.tmp / "second.png"),
        )
        second_envelope = self.stdout_envelope(second)
        self.assert_envelope_shape(second_envelope, "observe", seq=2)
        self.assertEqual(second_envelope["session_id"], envelope["session_id"])
        self.assertNotEqual(second_envelope["command_id"], envelope["command_id"])
        self.assertEqual(second_envelope["result"]["title"], "Second Page")
        self.assertEqual(len(_read_jsonl(self.tmp / "dive.log")), 2)

    def test_observe_playwright_screenshot(self):
        if not (playwright_installed() and discover_browsers()):
            self.skipTest("Playwright + Chromium are not installed")
        out = self.tmp / "observe-browser.png"
        proc = self.run_cli(
            "observe",
            self.base_url + "/",
            "--backend",
            "playwright",
            "--out",
            str(out),
            "--width",
            "1000",
            "--height",
            "700",
        )
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "observe", seq=1)
        result = envelope["result"]
        self.assertEqual(result["backend"], "playwright")
        self.assertEqual(result["screenshot_kind"], "viewport")
        self.assertEqual(result["title"], "Dive Test Page")
        self.assertEqual(result["status"], 200)
        self.assertIn("Dive Test Page", result["headings"])
        self.assertIn("Hello from the local test server.", result["text"])
        self.assertTrue(any(link["href"].endswith("/second") for link in result["links"]))
        self.assert_png(out, 1000, 700)
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])

    def test_observe_bad_url_logs_failure(self):
        proc = self.run_cli("observe", "ftp://example.com/", "--backend", "http")
        envelope = self.failed_envelope(proc)
        self.assertEqual(envelope["action"], "observe")
        self.assertEqual(envelope["seq"], 1)
        self.assertIn("unsupported URL", envelope["error"])
        log_lines = _read_jsonl(self.tmp / "dive.log")
        self.assertEqual(log_lines, [envelope])


class TestAct(DiveCLITestBase):
    def test_act_playwright_click_type_press_and_screenshot(self):
        if not (playwright_installed() and discover_browsers()):
            self.skipTest("Playwright + Chromium are not installed")
        out = self.tmp / "act.png"
        proc = self.run_cli(
            "act",
            self.base_url + "/",
            "--backend",
            "playwright",
            "--click",
            "#btn",
            "--into",
            "#name",
            "--type",
            "Buffy",
            "--press",
            "Enter",
            "--out",
            str(out),
            "--wait-ms",
            "250",
        )
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "act", seq=1)
        result = envelope["result"]
        self.assertEqual(result["backend"], "playwright")
        self.assertEqual(result["screenshot_kind"], "viewport")
        self.assertEqual(result["title"], "Dive Test Page")
        self.assertEqual([step["action"] for step in result["steps"]], ["open", "click", "type", "press"])
        self.assertEqual(result["steps"][1]["selector"], "#btn")
        self.assertEqual(result["steps"][2], {"action": "type", "selector": "#name", "text": "Buffy", "ok": True})
        self.assertEqual(result["steps"][3], {"action": "press", "key": "Enter", "ok": True})
        self.assertIn("clicked", result["text"])
        self.assertIn("enter:Buffy", result["text"])
        self.assert_png(out, 1280, 800)
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])

    def test_act_http_fallback_open_only_and_interaction_failure(self):
        out = self.tmp / "act-http.png"
        proc = self.run_cli(
            "act",
            self.base_url + "/",
            "--backend",
            "http",
            "--out",
            str(out),
            "--width",
            "800",
            "--height",
            "600",
        )
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "act", seq=1)
        result = envelope["result"]
        self.assertEqual(result["backend"], "http")
        self.assertEqual(result["screenshot_kind"], "summary_card")
        self.assertEqual(result["steps"], [{"action": "open", "target": self.base_url + "/", "ok": True}])
        self.assertEqual(result["title"], "Dive Test Page")
        self.assert_png(out, 800, 600)

        failed = self.run_cli(
            "act",
            self.base_url + "/",
            "--backend",
            "http",
            "--click",
            "#btn",
            "--out",
            str(self.tmp / "act-failed.png"),
        )
        failed_envelope = self.failed_envelope(failed)
        self.assertEqual(failed_envelope["action"], "act")
        self.assertEqual(failed_envelope["seq"], 2)
        self.assertIn("needs Playwright and Chromium", failed_envelope["error"])
        self.assertEqual(failed_envelope["result"], {})
        self.assertEqual(len(_read_jsonl(self.tmp / "dive.log")), 2)

    def test_act_missing_selector_logs_failure(self):
        if not (playwright_installed() and discover_browsers()):
            self.skipTest("Playwright + Chromium are not installed")
        failed = self.run_cli(
            "act",
            self.base_url + "/",
            "--backend",
            "playwright",
            "--click",
            "#does-not-exist",
            "--timeout",
            "2",
        )
        envelope = self.failed_envelope(failed)
        self.assertEqual(envelope["action"], "act")
        self.assertEqual(envelope["seq"], 1)
        self.assertIn("Playwright act failed", envelope["error"])
        self.assertIn("open", envelope["error"])
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])


class TestAnnotate(DiveCLITestBase):
    def test_annotate_draws_all_shapes_and_labels(self):
        source = self.tmp / "input.png"
        output = self.tmp / "annotated.png"
        base = Canvas(320, 200, (10, 20, 30))
        base.fill_rect(100, 50, 100, 80, (40, 60, 80))
        base.save(source)

        proc = self.run_cli(
            "annotate",
            str(source),
            "--out",
            str(output),
            "--box",
            "20,20,80,50",
            "--circle",
            "250,60,30",
            "--arrow",
            "30,170,150,140",
            "--label",
            "180,150,TARGET",
            "--color",
            "#ff0000",
            "--thickness",
            "3",
            "--scale",
            "2",
        )
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "annotate", seq=1)
        result = envelope["result"]
        self.assertEqual(result["shape_count"], 4)
        self.assertEqual([shape["type"] for shape in result["shapes"]], ["box", "circle", "arrow", "label"])
        self.assertEqual(result["shapes"][0], {"type": "box", "x": 20, "y": 20, "width": 80, "height": 50})
        self.assertEqual(result["shapes"][3], {"type": "label", "x": 180, "y": 150, "text": "TARGET"})
        self.assertEqual(result["width"], 320)
        self.assertEqual(result["height"], 200)
        self.assertEqual(result["color"], "#ff0000")
        self.assert_png(output, 320, 200)

        _, _, pixels = read_png(output)
        canvas = Canvas.__new__(Canvas)
        canvas.width, canvas.height, canvas.pixels = 320, 200, pixels
        self.assertEqual(canvas.get_pixel(0, 0), (10, 20, 30))
        self.assertEqual(canvas.get_pixel(150, 90), (40, 60, 80))
        self.assertEqual(canvas.get_pixel(20, 20), (255, 0, 0))  # box edge
        self.assertEqual(canvas.get_pixel(250, 30), (255, 0, 0))  # circle ring
        self.assertEqual(canvas.get_pixel(30, 170), (255, 0, 0))  # arrow start
        red_pixels = sum(1 for i in range(0, len(pixels), 3) if pixels[i : i + 3] == b"\xff\x00\x00")
        self.assertGreater(red_pixels, 150)
        label_region_has_dark_background = any(
            canvas.get_pixel(x, y) == (15, 23, 42) for x in range(170, 300) for y in range(140, 175)
        )
        self.assertTrue(label_region_has_dark_background)
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])

    def test_annotate_rejects_no_shapes_and_keeps_input_intact(self):
        source = self.tmp / "input.png"
        Canvas(64, 48, (1, 2, 3)).save(source)
        before = source.read_bytes()
        proc = self.run_cli("annotate", str(source), "--out", str(self.tmp / "out.png"))
        envelope = self.failed_envelope(proc)
        self.assertEqual(envelope["action"], "annotate")
        self.assertIn("add at least one", envelope["error"])
        self.assertEqual(source.read_bytes(), before)
        self.assertFalse((self.tmp / "out.png").exists())
        self.assertEqual(len(_read_jsonl(self.tmp / "dive.log")), 1)

    def test_annotate_rejects_non_png_input(self):
        source = self.tmp / "input.txt"
        source.write_text("not an image", encoding="utf-8")
        proc = self.run_cli("annotate", str(source), "--out", str(self.tmp / "out.png"), "--box", "1,1,5,5")
        envelope = self.failed_envelope(proc)
        self.assertIn("could not read PNG", envelope["error"])


class TestStatusLogStop(DiveCLITestBase):
    def test_status_reports_machine_tools_browsers_disk(self):
        proc = self.run_cli("status")
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "status", seq=1)
        result = envelope["result"]
        self.assertEqual(result["machine"]["python"], sys.version.split()[0])
        self.assertEqual(result["machine"]["cwd"], str(self.tmp))
        self.assertEqual(result["machine"]["session_id"], envelope["session_id"])
        self.assertIn("display", result["machine"])
        self.assertIn("headless_environment", result["machine"])
        self.assertIn("git", result["tools"])
        self.assertIn("installed", result["playwright"])
        self.assertIsInstance(result["playwright"]["installed"], bool)
        self.assertIsInstance(result["browsers"], list)
        for browser in result["browsers"]:
            self.assertIn("path", browser)
            self.assertIn("source", browser)
        self.assertGreater(result["disk"]["total_gb"], 0)
        self.assertGreaterEqual(result["disk"]["free_gb"], 0)
        self.assertGreaterEqual(result["disk"]["used_percent"], 0)
        self.assertLessEqual(result["disk"]["used_percent"], 100)
        self.assertEqual(result["log"]["events_before_this_one"], 0)
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])
        self.assertTrue((self.tmp / ".dive_session.json").is_file())

    def test_log_appends_event_and_prints_tail(self):
        first = self.run_cli("log", "first", "note", "--tail", "1")
        self.assertEqual(first.returncode, 0, msg=first.stderr)
        first_lines = [json.loads(line) for line in first.stdout.splitlines() if line.strip()]
        self.assertEqual(len(first_lines), 1)
        self.assertEqual(first_lines[0]["seq"], 1)
        self.assertEqual(first_lines[0]["action"], "log")
        self.assertEqual(first_lines[0]["result"], {"message": "first note"})
        self.assert_envelope_shape(first_lines[0], "log", seq=1)

        second = self.run_cli("log", "second", "note", "--tail", "5")
        self.assertEqual(second.returncode, 0, msg=second.stderr)
        second_lines = [json.loads(line) for line in second.stdout.splitlines() if line.strip()]
        self.assertEqual(len(second_lines), 2)
        self.assertEqual([line["seq"] for line in second_lines], [1, 2])
        self.assertEqual(second_lines[1]["result"], {"message": "second note"})
        self.assertEqual(second_lines[0]["session_id"], second_lines[1]["session_id"])
        self.assertNotEqual(second_lines[0]["command_id"], second_lines[1]["command_id"])
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), second_lines)

    def test_log_defaults_to_tail_of_full_log(self):
        for note in ("one", "two", "three"):
            proc = self.run_cli("log", note, "--tail", "1")
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        out = self.run_cli("log", "four", "--tail", "2")
        self.assertEqual(out.returncode, 0, msg=out.stderr)
        lines = [json.loads(line) for line in out.stdout.splitlines() if line.strip()]
        self.assertEqual([line["result"]["message"] for line in lines], ["three", "four"])
        self.assertEqual(len(_read_jsonl(self.tmp / "dive.log")), 4)

    def test_stop_is_logged_and_reports_no_active_sessions(self):
        proc = self.run_cli("stop")
        envelope = self.stdout_envelope(proc)
        self.assert_envelope_shape(envelope, "stop", seq=1)
        self.assertTrue(envelope["result"]["stopped"])
        self.assertEqual(envelope["result"]["active_sessions"], 0)
        self.assertEqual(_read_jsonl(self.tmp / "dive.log"), [envelope])

    def test_custom_log_path_and_env_session(self):
        log_path = self.tmp / "nested" / "custom.jsonl"
        env = {"DIVE_SESSION_ID": "buffy-test-session"}
        proc = self.run_cli("--log", str(log_path), "log", "hello", env_extra=env)
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        envelope = json.loads(proc.stdout.strip().splitlines()[-1])
        self.assertEqual(envelope["session_id"], "buffy-test-session")
        self.assertEqual(envelope["action"], "log")
        self.assertEqual(_read_jsonl(log_path), [envelope])
        self.assertFalse((self.tmp / ".dive_session.json").exists())


class TestPNG(unittest.TestCase):
    def test_canvas_roundtrip(self):
        with tempfile.TemporaryDirectory(prefix="dive-png-") as tmp:
            path = Path(tmp) / "roundtrip.png"
            canvas = Canvas(17, 9, (12, 34, 56))
            canvas.set_pixel(0, 0, (255, 0, 0))
            canvas.set_pixel(16, 8, (0, 255, 0))
            canvas.fill_rect(2, 2, 3, 3, (1, 2, 3))
            canvas.save(path)
            width, height, pixels = read_png(path)
            self.assertEqual((width, height), (17, 9))
            loaded = Canvas.__new__(Canvas)
            loaded.width, loaded.height, loaded.pixels = width, height, pixels
            self.assertEqual(loaded.get_pixel(0, 0), (255, 0, 0))
            self.assertEqual(loaded.get_pixel(16, 8), (0, 255, 0))
            self.assertEqual(loaded.get_pixel(2, 2), (1, 2, 3))
            self.assertEqual(loaded.get_pixel(10, 5), (12, 34, 56))

    def test_bad_png_raises(self):
        with tempfile.TemporaryDirectory(prefix="dive-png-") as tmp:
            path = Path(tmp) / "bad.png"
            path.write_bytes(b"not a png")
            with self.assertRaises(PNGError):
                read_png(path)

    def test_parse_color(self):
        self.assertEqual(parse_color("#abc"), (170, 187, 204))
        self.assertEqual(parse_color("112233"), (17, 34, 51))
        with self.assertRaises(ValueError):
            parse_color("#12345")


if __name__ == "__main__":
    unittest.main(verbosity=2)
