"""Predefined student scenario routing and source-traceability evaluation (N = 36 scenarios)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evaluation"))

from stats_utils import wilson_ci
from univer_guide.router import route_guidance, search_situations
from univer_guide.schema import load_knowledge_base, validate_knowledge_base


EXPECTED_OFFICIAL_PAIRS = {
    # RNU Fergana Branch (9 official, 1 general fallback: dormitory)
    ("rnu_fergana", "admission"),
    ("rnu_fergana", "tuition_contract"),
    ("rnu_fergana", "schedule_portal"),
    ("rnu_fergana", "certificates"),
    ("rnu_fergana", "exam_retakes"),
    ("rnu_fergana", "transfer_mobility"),
    ("rnu_fergana", "scholarships"),
    ("rnu_fergana", "library_thesis"),
    ("rnu_fergana", "official_contacts"),
    # FerSU (7 official, 3 general fallbacks)
    ("fersu", "admission"),
    ("fersu", "tuition_contract"),
    ("fersu", "schedule_portal"),
    ("fersu", "certificates"),
    ("fersu", "dormitory"),
    ("fersu", "library_thesis"),
    ("fersu", "official_contacts"),
    # FSTU (6 official, 4 general fallbacks)
    ("fstu", "admission"),
    ("fstu", "schedule_portal"),
    ("fstu", "certificates"),
    ("fstu", "dormitory"),
    ("fstu", "library_thesis"),
    ("fstu", "official_contacts"),
}

KEYWORD_SCENARIOS = [
    ("KW-01", "rnu_fergana", "yotoqxona", "dormitory"),
    ("KW-02", "rnu_fergana", "erasmus", "transfer_mobility"),
    ("KW-03", "fersu", "rekvizit", "tuition_contract"),
    ("KW-04", "fstu", "hemis", "schedule_portal"),
    ("KW-05", "fersu", "unilibrary", "library_thesis"),
    ("KW-06", None, "qabul", "admission"),
]


def run_scenario_evaluation(data_dir: Path, results_dir: Path) -> dict[str, Any]:
    kb = load_knowledge_base(data_dir)
    schema_report = validate_knowledge_base(kb)
    rows: list[dict[str, Any]] = []

    scenario_idx = 0
    for uni in sorted(kb.universities, key=lambda u: u["priority"]):
        for sit in sorted(kb.situations, key=lambda s: s["order"]):
            scenario_idx += 1
            uid = uni["university_id"]
            sid = sit["situation_id"]
            expected_mode = "university_official" if (uid, sid) in EXPECTED_OFFICIAL_PAIRS else "general_fallback"

            res = route_guidance(kb, uid, sid)
            mode_ok = res["primary_mode"] == expected_mode
            no_leakage = all(
                card["university_id"] in (None, uid) for card in res["ordered_results"]
            )
            priority_ok = True
            traceable_ok = True
            label_ok = True

            if expected_mode == "university_official":
                first = res["ordered_results"][0]
                priority_ok = (not first["is_general"]) and first["university_id"] == uid
                traceable_ok = (
                    len(first.get("sources", [])) > 0
                    and all(bool(s.get("source_url")) for s in first["sources"])
                    and bool(first.get("last_verified_at"))
                )
                label_ok = first.get("badge_uz") == "Rasmiy OTM yo'riqnomasi"
            else:
                first = res["ordered_results"][0]
                priority_ok = bool(first["is_general"])
                label_ok = (
                    first.get("badge_uz") == "Umumiy tavsiya"
                    and bool(first.get("general_disclaimer_uz"))
                )

            passed = mode_ok and no_leakage and priority_ok and traceable_ok and label_ok
            rows.append(
                {
                    "scenario_id": f"SC-{scenario_idx:02d}",
                    "scenario_type": "matrix_navigation",
                    "university_id": uid,
                    "situation_id": sid,
                    "query": "",
                    "expected_mode": expected_mode,
                    "actual_mode": res["primary_mode"],
                    "primary_instruction_id": res["ordered_results"][0]["instruction_id"],
                    "sources_count": len(res["ordered_results"][0].get("sources", [])),
                    "passed": passed,
                }
            )

    for kw_id, uid, query, expected_sid in KEYWORD_SCENARIOS:
        hits = search_situations(kb, query)
        top_sid = hits[0]["situation_id"] if hits else None
        route_res = route_guidance(kb, uid, top_sid) if top_sid else None
        expected_uid = uid or "rnu_fergana"
        passed = (
            top_sid == expected_sid
            and route_res is not None
            and route_res["university"]["university_id"] == expected_uid
            and len(route_res["ordered_results"]) >= 1
        )
        rows.append(
            {
                "scenario_id": kw_id,
                "scenario_type": "uzbek_keyword_search",
                "university_id": expected_uid,
                "situation_id": top_sid or "NONE",
                "query": query,
                "expected_mode": expected_sid,
                "actual_mode": top_sid or "NONE",
                "primary_instruction_id": route_res["ordered_results"][0]["instruction_id"] if route_res else "NONE",
                "sources_count": len(route_res["ordered_results"][0].get("sources", [])) if route_res else 0,
                "passed": passed,
            }
        )

    n_total = len(rows)
    n_passed = sum(1 for r in rows if r["passed"])
    official_total = schema_report["metrics"]["official_instructions_count"]
    official_traceable = schema_report["metrics"]["official_traceable_count"]

    summary = {
        "n_scenarios": n_total,
        "n_passed": n_passed,
        "routing_accuracy": wilson_ci(n_passed, n_total),
        "matrix_official_routes": sum(1 for r in rows if r["scenario_type"] == "matrix_navigation" and r["expected_mode"] == "university_official"),
        "matrix_general_fallback_routes": sum(1 for r in rows if r["scenario_type"] == "matrix_navigation" and r["expected_mode"] == "general_fallback"),
        "keyword_scenarios_passed": sum(1 for r in rows if r["scenario_type"] == "uzbek_keyword_search" and r["passed"]),
        "source_reference_completeness": wilson_ci(official_traceable, official_total),
        "schema_metrics": schema_report["metrics"],
        "scenarios": rows,
    }

    results_dir.mkdir(parents=True, exist_ok=True)
    with (results_dir / "scenario_eval.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    with (results_dir / "scenario_eval.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return summary


if __name__ == "__main__":
    out = run_scenario_evaluation(ROOT / "data", ROOT / "results")
    print(json.dumps({k: v for k, v in out.items() if k != "scenarios"}, indent=2))
