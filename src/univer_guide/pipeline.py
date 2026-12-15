"""End-to-end source monitoring pipeline, review-gating, and static web bundle builder."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from univer_guide.differ import detect_change_normalized
from univer_guide.extractor import ExtractedPage, extract_and_normalize
from univer_guide.fetcher import FetchResult, fetch_page
from univer_guide.schema import KnowledgeBase, load_knowledge_base, validate_knowledge_base


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _snapshot_path(snapshots_dir: Path, source_id: str) -> Path:
    return snapshots_dir / f"{source_id}.json"


def load_snapshot(snapshots_dir: Path, source_id: str) -> dict[str, Any] | None:
    path = _snapshot_path(snapshots_dir, source_id)
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_snapshot(snapshots_dir: Path, source_id: str, page: ExtractedPage, checked_at: str) -> None:
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_id": source_id,
        "last_good_checked_at": checked_at,
        "raw_sha256": page.raw_sha256,
        "normalized_sha256": page.normalized_sha256,
        "normalized_text": page.normalized_text,
        "word_count": page.word_count,
        "factual_entities": page.factual_entities,
        "used_selector": page.used_selector,
    }
    with _snapshot_path(snapshots_dir, source_id).open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)


def _page_from_snapshot(snap: dict[str, Any]) -> ExtractedPage:
    return ExtractedPage(
        raw_sha256=snap["raw_sha256"],
        normalized_text=snap["normalized_text"],
        normalized_sha256=snap["normalized_sha256"],
        word_count=snap["word_count"],
        factual_entities=snap.get("factual_entities", {}),
        used_selector=snap.get("used_selector", "snapshot"),
    )


def find_affected_instructions(kb: KnowledgeBase, source_id: str) -> list[str]:
    """Return instruction_ids linked to the given source_id."""
    return [
        inst["instruction_id"]
        for inst in kb.instructions
        if not inst.get("is_general") and source_id in inst.get("source_ids", [])
    ]


def run_monitoring_cycle(
    data_dir: str | Path,
    snapshots_dir: str | Path | None = None,
    reports_dir: str | Path | None = None,
    timeout_seconds: float = 15.0,
    min_changed_tokens: int = 3,
    use_entity_guard: bool = True,
    source_filter: list[str] | None = None,
    run_mode: str = "live_http",
) -> dict[str, Any]:
    """Execute one full monitoring pass over sources.json.

    Key safety invariants (Annex I Tasks 3 & 6):
      - Never overwrites published guidance automatically upon detecting a source change.
      - Flags affected instructions in `review_queue.json` as `review_required`.
      - Retains the last-known-good snapshot untouched when a fetch or parse failure occurs.
    """
    data_path = Path(data_dir)
    snap_path = Path(snapshots_dir) if snapshots_dir else data_path / "snapshots"
    rep_path = Path(reports_dir) if reports_dir else data_path / "reports"
    snap_path.mkdir(parents=True, exist_ok=True)
    rep_path.mkdir(parents=True, exist_ok=True)

    kb = load_knowledge_base(data_path)
    checked_at = utc_now_iso()
    session = requests.Session()

    sources = kb.sources
    if source_filter:
        allowed = set(source_filter)
        sources = [s for s in sources if s["source_id"] in allowed]

    source_results: list[dict[str, Any]] = []
    review_queue: list[dict[str, Any]] = []
    instruction_flags: dict[str, str] = {}

    counts = {
        "total_checked": 0,
        "unchanged": 0,
        "baseline_initialized": 0,
        "changed_flagged": 0,
        "failed": 0,
        "last_good_retained_on_failure": 0,
    }

    for src in sources:
        counts["total_checked"] += 1
        sid = src["source_id"]
        url = src["source_url"]
        affected = find_affected_instructions(kb, sid)
        prev_snap = load_snapshot(snap_path, sid)

        fetch: FetchResult = fetch_page(url, timeout_seconds=timeout_seconds, session=session)
        if not fetch.ok or not fetch.html:
            counts["failed"] += 1
            # sayt ishlamay qolsa eski snapshotni saqlab qolamiz, o'chirmaymiz
            retained = prev_snap is not None
            if retained:
                counts["last_good_retained_on_failure"] += 1
            for iid in affected:
                # Preserve existing review_required priority over transient unavailability
                if instruction_flags.get(iid) != "review_required":
                    instruction_flags[iid] = "source_unavailable"
            source_results.append(
                {
                    "source_id": sid,
                    "university_id": src["university_id"],
                    "source_url": url,
                    "status": "failed",
                    "http_status": fetch.status_code,
                    "error_type": fetch.error_type,
                    "error_message": fetch.error_message,
                    "latency_ms": fetch.latency_ms,
                    "last_good_snapshot_retained": retained,
                    "affected_instructions": affected,
                    "checked_at": checked_at,
                }
            )
            continue

        extracted = extract_and_normalize(
            fetch.html,
            css_selector=src.get("css_selector", "main, article, body"),
            strip_selectors=src.get("strip_selectors", []),
        )
        if extracted.word_count == 0:
            counts["failed"] += 1
            retained = prev_snap is not None
            if retained:
                counts["last_good_retained_on_failure"] += 1
            for iid in affected:
                if instruction_flags.get(iid) != "review_required":
                    instruction_flags[iid] = "source_unavailable"
            source_results.append(
                {
                    "source_id": sid,
                    "university_id": src["university_id"],
                    "source_url": url,
                    "status": "failed",
                    "http_status": fetch.status_code,
                    "error_type": "empty_extracted_text",
                    "error_message": "No readable text remained after HTML extraction",
                    "latency_ms": fetch.latency_ms,
                    "last_good_snapshot_retained": retained,
                    "affected_instructions": affected,
                    "checked_at": checked_at,
                }
            )
            continue

        if prev_snap is None:
            # birinchi marta tekshirilganda baza sifatida yoziladi
            save_snapshot(snap_path, sid, extracted, checked_at)
            counts["baseline_initialized"] += 1
            source_results.append(
                {
                    "source_id": sid,
                    "university_id": src["university_id"],
                    "source_url": url,
                    "status": "baseline_initialized",
                    "http_status": fetch.status_code,
                    "latency_ms": fetch.latency_ms,
                    "word_count": extracted.word_count,
                    "affected_instructions": affected,
                    "checked_at": checked_at,
                }
            )
            continue

        prev_page = _page_from_snapshot(prev_snap)
        diff = detect_change_normalized(
            prev_page,
            extracted,
            min_changed_tokens=min_changed_tokens,
            use_entity_guard=use_entity_guard,
        )

        if diff.changed:
            counts["changed_flagged"] += 1
            # yangi o'zgarishni darrov chiqarmaymiz, avval tekshirish kerak
            for iid in affected:
                instruction_flags[iid] = "review_required"
            review_item = {
                "source_id": sid,
                "university_id": src["university_id"],
                "source_url": url,
                "detected_at": checked_at,
                "reason": diff.reason,
                "changed_tokens": diff.changed_tokens,
                "similarity_ratio": diff.similarity_ratio,
                "entity_changes": diff.entity_changes,
                "diff_preview": diff.diff_preview,
                "affected_instructions": affected,
                "action_required": "Review official source change and approve updated instruction before publishing.",
            }
            review_queue.append(review_item)
            source_results.append(
                {
                    "source_id": sid,
                    "university_id": src["university_id"],
                    "source_url": url,
                    "status": "changed_flagged",
                    "http_status": fetch.status_code,
                    "latency_ms": fetch.latency_ms,
                    "reason": diff.reason,
                    "changed_tokens": diff.changed_tokens,
                    "similarity_ratio": diff.similarity_ratio,
                    "affected_instructions": affected,
                    "checked_at": checked_at,
                }
            )
        else:
            counts["unchanged"] += 1
            source_results.append(
                {
                    "source_id": sid,
                    "university_id": src["university_id"],
                    "source_url": url,
                    "status": "unchanged",
                    "http_status": fetch.status_code,
                    "latency_ms": fetch.latency_ms,
                    "reason": diff.reason,
                    "changed_tokens": diff.changed_tokens,
                    "similarity_ratio": diff.similarity_ratio,
                    "affected_instructions": affected,
                    "checked_at": checked_at,
                }
            )

    report = {
        "checked_at": checked_at,
        "run_mode": run_mode,
        "detector_config": {
            "min_changed_tokens": min_changed_tokens,
            "use_entity_guard": use_entity_guard,
        },
        "summary": counts,
        "instruction_flags": instruction_flags,
        "sources": source_results,
    }

    with (rep_path / "latest_monitor_report.json").open("w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    with (rep_path / "review_queue.json").open("w", encoding="utf-8") as fh:
        json.dump(
            {
                "updated_at": checked_at,
                "pending_count": len(review_queue),
                "items": review_queue,
            },
            fh,
            ensure_ascii=False,
            indent=2,
        )

    history_entry = {
        "checked_at": checked_at,
        "run_mode": run_mode,
        "summary": counts,
    }
    with (rep_path / "monitor_history.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(history_entry, ensure_ascii=False) + "\n")

    return report


def export_web_bundle(
    data_dir: str | Path,
    output_path: str | Path,
    reports_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Export validated knowledge base and latest review status into a static JSON bundle for GitHub Pages."""
    data_path = Path(data_dir)
    rep_path = Path(reports_dir) if reports_dir else data_path / "reports"
    kb = load_knowledge_base(data_path)
    validation = validate_knowledge_base(kb)
    if not validation["valid"]:
        raise ValueError(f"Cannot export invalid knowledge base: {validation['errors']}")

    latest_report: dict[str, Any] | None = None
    report_file = rep_path / "latest_monitor_report.json"
    if report_file.exists():
        with report_file.open("r", encoding="utf-8") as fh:
            latest_report = json.load(fh)

    flags = (latest_report or {}).get("instruction_flags", {})
    published_instructions: list[dict[str, Any]] = []
    for inst in kb.instructions:
        item = dict(inst)
        if not item.get("is_general") and item["instruction_id"] in flags:
            item["review_status"] = flags[item["instruction_id"]]
        published_instructions.append(item)

    bundle = {
        "generated_at": utc_now_iso(),
        "validation_metrics": validation["metrics"],
        "monitor_summary": (latest_report or {}).get("summary"),
        "monitor_checked_at": (latest_report or {}).get("checked_at"),
        "monitor_run_mode": (latest_report or {}).get("run_mode", "verified_baseline"),
        "universities": sorted(kb.universities, key=lambda u: u.get("priority", 99)),
        "situations": sorted(kb.situations, key=lambda s: s.get("order", 99)),
        "sources": kb.sources,
        "instructions": published_instructions,
    }

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        json.dump(bundle, fh, ensure_ascii=False, indent=2)
    return bundle
