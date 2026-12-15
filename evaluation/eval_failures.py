"""Controlled HTTP fault-injection & last-known-good retention evaluation (N = 24 trials)."""

from __future__ import annotations

import csv
import json
import socket
import statistics
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evaluation"))

from stats_utils import wilson_ci
from univer_guide.pipeline import load_snapshot, run_monitoring_cycle


def _get_unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run_failure_evaluation(results_dir: Path) -> dict[str, Any]:
    """Run 24 controlled HTTP fault & healthy control trials against a local HTTP test server."""
    healthy_html = (
        "<html><body><main><h1>RNU Fergana Contacts</h1>"
        "<p>Address: 48 Al-Fergana Street. Phone: +998 73 240 01 14.</p></main></body></html>"
    ).encode("utf-8")

    route_table: dict[str, tuple[int, str, bytes, float]] = {
        "/ok": (200, "text/html; charset=utf-8", healthy_html, 0.0),
        "/err_404": (404, "text/html; charset=utf-8", b"<h1>404 Not Found</h1>", 0.0),
        "/err_403": (403, "text/html; charset=utf-8", b"<h1>403 Forbidden</h1>", 0.0),
        "/err_500": (500, "text/html; charset=utf-8", b"<h1>500 Internal Server Error</h1>", 0.0),
        "/err_502": (502, "text/html; charset=utf-8", b"<h1>502 Bad Gateway</h1>", 0.0),
        "/err_503": (503, "text/html; charset=utf-8", b"<h1>503 Service Unavailable</h1>", 0.0),
        "/timeout": (200, "text/html; charset=utf-8", healthy_html, 2.8),
        "/empty": (200, "text/html; charset=utf-8", b"", 0.0),
        "/malformed": (200, "text/html; charset=utf-8", b"PLAIN TEXT WITHOUT ANY TAGS", 0.0),
        "/binary_pdf": (200, "application/pdf", b"%PDF-1.7 binary content", 0.0),
    }

    class FaultHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, ctype, body, delay = route_table.get(
                self.path, (404, "text/html; charset=utf-8", b"Missing", 0.0)
            )
            if delay > 0:
                time.sleep(delay)
            try:
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                return

        def log_message(self, format: str, *args) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), FaultHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    closed_port = _get_unused_port()

    trials_spec = [
        ("FT-01", "http_404", f"http://127.0.0.1:{port}/err_404", True),
        ("FT-02", "http_404", f"http://127.0.0.1:{port}/err_404", True),
        ("FT-03", "http_404", f"http://127.0.0.1:{port}/err_404", True),
        ("FT-04", "http_404", f"http://127.0.0.1:{port}/err_404", True),
        ("FT-05", "http_4xx", f"http://127.0.0.1:{port}/err_403", True),
        ("FT-06", "http_4xx", f"http://127.0.0.1:{port}/err_403", True),
        ("FT-07", "http_5xx", f"http://127.0.0.1:{port}/err_500", True),
        ("FT-08", "http_5xx", f"http://127.0.0.1:{port}/err_502", True),
        ("FT-09", "http_5xx", f"http://127.0.0.1:{port}/err_503", True),
        ("FT-10", "http_5xx", f"http://127.0.0.1:{port}/err_503", True),
        ("FT-11", "timeout", f"http://127.0.0.1:{port}/timeout", True),
        ("FT-12", "timeout", f"http://127.0.0.1:{port}/timeout", True),
        ("FT-13", "timeout", f"http://127.0.0.1:{port}/timeout", True),
        ("FT-14", "connection_error", f"http://127.0.0.1:{closed_port}/down", True),
        ("FT-15", "connection_error", f"http://127.0.0.1:{closed_port}/down", True),
        ("FT-16", "empty_content", f"http://127.0.0.1:{port}/empty", True),
        ("FT-17", "empty_content", f"http://127.0.0.1:{port}/empty", True),
        ("FT-18", "empty_content", f"http://127.0.0.1:{port}/empty", True),
        ("FT-19", "malformed_html", f"http://127.0.0.1:{port}/malformed", True),
        ("FT-20", "malformed_html", f"http://127.0.0.1:{port}/malformed", True),
        ("FT-21", "non_html_content", f"http://127.0.0.1:{port}/binary_pdf", True),
        ("FT-22", "non_html_content", f"http://127.0.0.1:{port}/binary_pdf", True),
        ("FT-23", "healthy_control", f"http://127.0.0.1:{port}/ok", False),
        ("FT-24", "healthy_control", f"http://127.0.0.1:{port}/ok", False),
    ]

    rows: list[dict[str, Any]] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            data_dir.mkdir(parents=True)

            (data_dir / "universities.json").write_text(
                json.dumps([{
                    "university_id": "rnu_fergana",
                    "priority": 1,
                    "is_default": True,
                    "short_code": "RNU",
                    "name_uz": "RNU Farg'ona",
                    "name_en": "RNU Fergana",
                    "city_uz": "Farg'ona",
                    "address_uz": "48 Al-Fergana",
                    "website": f"http://127.0.0.1:{port}/ok",
                    "email": "info@rnu.uz",
                    "phones": ["+998 73 240 01 14"],
                    "source_url": f"http://127.0.0.1:{port}/ok",
                    "source_type": "official_university_page",
                    "date_captured": "2026-12-14",
                }]),
                encoding="utf-8",
            )
            (data_dir / "situations.json").write_text(
                json.dumps([{
                    "situation_id": "official_contacts",
                    "order": 1,
                    "title_uz": "Aloqa",
                    "title_en": "Contacts",
                    "summary_uz": "Aloqa",
                    "keywords_uz": ["aloqa"],
                }]),
                encoding="utf-8",
            )
            (data_dir / "instructions.json").write_text(
                json.dumps([
                    {
                        "instruction_id": "inst_ft",
                        "university_id": "rnu_fergana",
                        "situation_id": "official_contacts",
                        "is_general": False,
                        "title_uz": "RNU aloqa",
                        "summary_uz": "Aloqa",
                        "steps_uz": ["+998 73 240 01 14"],
                        "source_ids": ["src_ft"],
                        "last_verified_at": "2026-12-14",
                        "review_status": "verified",
                    },
                    {
                        "instruction_id": "gen_ft",
                        "university_id": None,
                        "situation_id": "official_contacts",
                        "is_general": True,
                        "title_uz": "Umumiy",
                        "summary_uz": "Umumiy",
                        "steps_uz": ["Rasmiy sahifaga kiring"],
                        "general_disclaimer_uz": "Umumiy tavsiya.",
                        "source_ids": [],
                        "last_verified_at": "2026-12-14",
                        "review_status": "verified",
                    },
                ]),
                encoding="utf-8",
            )

            # Initialize verified baseline snapshot from /ok
            def _write_source(url: str) -> None:
                (data_dir / "sources.json").write_text(
                    json.dumps([{
                        "source_id": "src_ft",
                        "university_id": "rnu_fergana",
                        "title": "Fault Injection Target",
                        "source_url": url,
                        "source_type": "official_university_page",
                        "language": "uz",
                        "css_selector": "main",
                        "strip_selectors": [],
                        "linked_situations": ["official_contacts"],
                        "date_captured": "2026-12-14",
                    }]),
                    encoding="utf-8",
                )

            _write_source(f"http://127.0.0.1:{port}/ok")
            run_monitoring_cycle(data_dir, timeout_seconds=0.3, run_mode="fault_injection_init")
            baseline_snap = load_snapshot(data_dir / "snapshots", "src_ft")
            assert baseline_snap is not None
            baseline_hash = baseline_snap["normalized_sha256"]

            for trial_id, expected_error, target_url, is_fault in trials_spec:
                _write_source(target_url)
                # timeout testi tezroq o'tishi uchun 0.25s, qolganlariga 3s berdik
                trial_timeout = 0.25 if expected_error == "timeout" else 3.0
                rep = run_monitoring_cycle(data_dir, timeout_seconds=trial_timeout, run_mode="fault_injection_eval")
                src_res = rep["sources"][0]
                current_snap = load_snapshot(data_dir / "snapshots", "src_ft")
                retained = current_snap is not None and current_snap["normalized_sha256"] == baseline_hash

                if is_fault:
                    detected_correctly = (
                        src_res["status"] == "failed"
                        and src_res["error_type"] == expected_error
                        and retained
                        and rep["instruction_flags"].get("inst_ft") == "source_unavailable"
                    )
                else:
                    detected_correctly = src_res["status"] == "unchanged" and retained

                rows.append(
                    {
                        "trial_id": trial_id,
                        "is_fault": is_fault,
                        "expected_error": expected_error,
                        "actual_status": src_res["status"],
                        "actual_error": src_res.get("error_type") or "none",
                        "http_status": src_res.get("http_status") or "NA",
                        "latency_ms": src_res["latency_ms"],
                        "snapshot_retained": retained,
                        "passed": detected_correctly,
                    }
                )
    finally:
        server.shutdown()
        server.server_close()

    fault_rows = [r for r in rows if r["is_fault"]]
    fault_detected = sum(1 for r in fault_rows if r["passed"])
    fault_retained = sum(1 for r in fault_rows if r["snapshot_retained"])
    all_passed = sum(1 for r in rows if r["passed"])
    latencies = [float(r["latency_ms"]) for r in rows]

    summary = {
        "n_trials_total": len(rows),
        "n_fault_trials": len(fault_rows),
        "n_control_trials": len(rows) - len(fault_rows),
        "overall_pass_rate": wilson_ci(all_passed, len(rows)),
        "fault_detection_and_categorization_rate": wilson_ci(fault_detected, len(fault_rows)),
        "last_good_snapshot_retention_rate": wilson_ci(fault_retained, len(fault_rows)),
        "latency_ms": {
            "min": round(min(latencies), 2),
            "median": round(statistics.median(latencies), 2),
            "max": round(max(latencies), 2),
        },
        "trials": rows,
    }

    results_dir.mkdir(parents=True, exist_ok=True)
    with (results_dir / "failure_eval.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    with (results_dir / "failure_eval.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return summary


if __name__ == "__main__":
    out = run_failure_evaluation(ROOT / "results")
    print(json.dumps({k: v for k, v in out.items() if k != "trials"}, indent=2))
