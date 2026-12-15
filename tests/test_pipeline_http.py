"""End-to-end HTTP monitoring pipeline tests using a real local mock HTTP server."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from univer_guide.pipeline import export_web_bundle, load_snapshot, run_monitoring_cycle


class _ControlledPagesState:
    def __init__(self) -> None:
        self.routes: dict[str, tuple[int, str, bytes, float]] = {}


def _make_handler(state: _ControlledPagesState):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, ctype, body, delay = state.routes.get(
                self.path, (404, "text/html; charset=utf-8", b"Not Found", 0.0)
            )
            if delay > 0:
                time.sleep(delay)
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args) -> None:
            return

    return Handler


class TestMonitoringPipelineEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self.state = _ControlledPagesState()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _make_handler(self.state))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.data_dir = self.tmp_path / "data"
        self.data_dir.mkdir(parents=True)

        # Create minimal valid KB pointed at local HTTP server
        (self.data_dir / "universities.json").write_text(
            json.dumps(
                [
                    {
                        "university_id": "rnu_fergana",
                        "priority": 1,
                        "is_default": True,
                        "short_code": "RNU",
                        "name_uz": "RNU Farg'ona",
                        "name_en": "RNU Fergana",
                        "city_uz": "Farg'ona",
                        "address_uz": "Al-Farg'ona 48",
                        "website": f"http://127.0.0.1:{self.port}/",
                        "email": "info@rnu.uz",
                        "phones": ["+998 73 240 01 14"],
                        "source_url": f"http://127.0.0.1:{self.port}/contacts",
                        "source_type": "official_university_page",
                        "date_captured": "2026-12-14",
                    }
                ]
            ),
            encoding="utf-8",
        )
        (self.data_dir / "situations.json").write_text(
            json.dumps(
                [
                    {
                        "situation_id": "admission",
                        "order": 1,
                        "title_uz": "Qabul",
                        "title_en": "Admission",
                        "summary_uz": "Qabul tartibi",
                        "keywords_uz": ["qabul"],
                    }
                ]
            ),
            encoding="utf-8",
        )
        (self.data_dir / "sources.json").write_text(
            json.dumps(
                [
                    {
                        "source_id": "src_test_adm",
                        "university_id": "rnu_fergana",
                        "title": "Test Admission Page",
                        "source_url": f"http://127.0.0.1:{self.port}/admission",
                        "source_type": "official_university_page",
                        "language": "uz",
                        "css_selector": "main",
                        "strip_selectors": ["header", "footer", ".visitor-counter"],
                        "linked_situations": ["admission"],
                        "date_captured": "2026-12-14",
                    }
                ]
            ),
            encoding="utf-8",
        )
        (self.data_dir / "instructions.json").write_text(
            json.dumps(
                [
                    {
                        "instruction_id": "inst_test_adm",
                        "university_id": "rnu_fergana",
                        "situation_id": "admission",
                        "is_general": False,
                        "title_uz": "Qabul yo'riqnomasi",
                        "summary_uz": "Bosqichlar",
                        "steps_uz": ["Anketa to'ldiring"],
                        "source_ids": ["src_test_adm"],
                        "last_verified_at": "2026-12-14",
                        "review_status": "verified",
                    },
                    {
                        "instruction_id": "gen_test_adm",
                        "university_id": None,
                        "situation_id": "admission",
                        "is_general": True,
                        "title_uz": "Umumiy tavsiya",
                        "summary_uz": "Umumiy",
                        "steps_uz": ["Hujjatlarni tayyorlang"],
                        "general_disclaimer_uz": "Bu umumiy tavsiya.",
                        "source_ids": [],
                        "last_verified_at": "2026-12-14",
                        "review_status": "verified",
                    },
                ]
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmpdir.cleanup()

    def test_baseline_noise_change_and_failure_retention(self) -> None:
        base_html = (
            "<html><body><header>10:00:00</header>"
            "<main><h1>Qabul 2026</h1><p>Muddat: 2026-08-25. Tel: +998 73 240 01 14</p>"
            "<div class='visitor-counter'>Views: 100</div></main></body></html>"
        )
        self.state.routes["/admission"] = (200, "text/html; charset=utf-8", base_html.encode(), 0.0)

        # Pass 1: baseline initialization
        rep1 = run_monitoring_cycle(self.data_dir, run_mode="controlled_test")
        self.assertEqual(rep1["summary"]["baseline_initialized"], 1)
        snap1 = load_snapshot(self.data_dir / "snapshots", "src_test_adm")
        self.assertIsNotNone(snap1)

        # Pass 2: volatile noise only -> unchanged
        noisy_html = base_html.replace("10:00:00", "22:11:44").replace("Views: 100", "Views: 999")
        self.state.routes["/admission"] = (200, "text/html; charset=utf-8", noisy_html.encode(), 0.0)
        rep2 = run_monitoring_cycle(self.data_dir, run_mode="controlled_test")
        self.assertEqual(rep2["summary"]["unchanged"], 1)
        self.assertEqual(rep2["summary"]["changed_flagged"], 0)

        # Pass 3: substantive deadline change -> flagged for review, baseline snapshot preserved
        changed_html = base_html.replace("2026-08-25", "2026-09-10")
        self.state.routes["/admission"] = (200, "text/html; charset=utf-8", changed_html.encode(), 0.0)
        rep3 = run_monitoring_cycle(self.data_dir, run_mode="controlled_test")
        self.assertEqual(rep3["summary"]["changed_flagged"], 1)
        self.assertEqual(rep3["instruction_flags"]["inst_test_adm"], "review_required")
        snap_after_change = load_snapshot(self.data_dir / "snapshots", "src_test_adm")
        self.assertEqual(snap_after_change["normalized_sha256"], snap1["normalized_sha256"])

        # Exported web bundle reflects review_required without altering published steps
        bundle = export_web_bundle(self.data_dir, self.tmp_path / "web" / "published_guide.json")
        pub_inst = [i for i in bundle["instructions"] if i["instruction_id"] == "inst_test_adm"][0]
        self.assertEqual(pub_inst["review_status"], "review_required")
        self.assertEqual(pub_inst["steps_uz"], ["Anketa to'ldiring"])

        # Pass 4: HTTP 503 outage -> eski tasdiqlangan snapshot o'chib ketmasligi kerak
        self.state.routes["/admission"] = (503, "text/html; charset=utf-8", b"Service Unavailable", 0.0)
        rep4 = run_monitoring_cycle(self.data_dir, run_mode="controlled_test")
        self.assertEqual(rep4["summary"]["failed"], 1)
        self.assertEqual(rep4["summary"]["last_good_retained_on_failure"], 1)
        self.assertEqual(rep4["sources"][0]["error_type"], "http_5xx")
        snap_after_fail = load_snapshot(self.data_dir / "snapshots", "src_test_adm")
        self.assertEqual(snap_after_fail["normalized_sha256"], snap1["normalized_sha256"])


if __name__ == "__main__":
    unittest.main()
