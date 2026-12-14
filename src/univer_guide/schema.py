"""Knowledge base schema loading and strict traceability validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

VALID_REVIEW_STATUSES = {"verified", "review_required", "source_unavailable"}
VALID_SOURCE_TYPES = {
    "official_university_page",
    "official_parent_policy_page",
    "official_portal_entry",
}
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass
class KnowledgeBase:
    """In-memory representation of the structured student support knowledge base."""

    universities: list[dict[str, Any]]
    situations: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    instructions: list[dict[str, Any]]

    @property
    def university_map(self) -> dict[str, dict[str, Any]]:
        return {u["university_id"]: u for u in self.universities}

    @property
    def situation_map(self) -> dict[str, dict[str, Any]]:
        return {s["situation_id"]: s for s in self.situations}

    @property
    def source_map(self) -> dict[str, dict[str, Any]]:
        return {s["source_id"]: s for s in self.sources}

    @property
    def instruction_map(self) -> dict[str, dict[str, Any]]:
        return {i["instruction_id"]: i for i in self.instructions}


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_knowledge_base(data_dir: str | Path) -> KnowledgeBase:
    """Load universities, situations, sources, and instructions from data_dir."""
    base = Path(data_dir)
    return KnowledgeBase(
        universities=_load_json(base / "universities.json"),
        situations=_load_json(base / "situations.json"),
        sources=_load_json(base / "sources.json"),
        instructions=_load_json(base / "instructions.json"),
    )


def _is_valid_http_url(url: str) -> bool:
    if not isinstance(url, str) or not url.strip():
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def validate_knowledge_base(kb: KnowledgeBase) -> dict[str, Any]:
    """Validate structural integrity, source provenance, and traceability completeness.

    Returns a dictionary containing:
      - valid (bool)
      - errors (list[str])
      - metrics (dict[str, Any]) including exact source-reference completeness
    """
    errors: list[str] = []

    uni_ids: set[str] = set()
    default_count = 0
    for uni in kb.universities:
        uid = uni.get("university_id")
        if not uid or uid in uni_ids:
            errors.append(f"Duplicate or missing university_id: {uid}")
        else:
            uni_ids.add(uid)
        if uni.get("is_default"):
            default_count += 1
        if not _is_valid_http_url(uni.get("source_url", "")):
            errors.append(f"University {uid} has invalid source_url")
        if not ISO_DATE_RE.match(str(uni.get("date_captured", ""))):
            errors.append(f"University {uid} has invalid date_captured")

    if default_count != 1:
        errors.append(f"Expected exactly 1 default university, found {default_count}")

    sit_ids: set[str] = set()
    for sit in kb.situations:
        sid = sit.get("situation_id")
        if not sid or sid in sit_ids:
            errors.append(f"Duplicate or missing situation_id: {sid}")
        else:
            sit_ids.add(sid)

    src_ids: set[str] = set()
    for src in kb.sources:
        src_id = src.get("source_id")
        if not src_id or src_id in src_ids:
            errors.append(f"Duplicate or missing source_id: {src_id}")
        else:
            src_ids.add(src_id)
        if src.get("university_id") not in uni_ids:
            errors.append(f"Source {src_id} references unknown university_id {src.get('university_id')}")
        if not _is_valid_http_url(src.get("source_url", "")):
            errors.append(f"Source {src_id} has invalid source_url: {src.get('source_url')}")
        if src.get("source_type") not in VALID_SOURCE_TYPES:
            errors.append(f"Source {src_id} has invalid source_type: {src.get('source_type')}")
        if not ISO_DATE_RE.match(str(src.get("date_captured", ""))):
            errors.append(f"Source {src_id} has invalid date_captured: {src.get('date_captured')}")
        for lsid in src.get("linked_situations", []):
            if lsid not in sit_ids:
                errors.append(f"Source {src_id} links to unknown situation_id {lsid}")

    inst_ids: set[str] = set()
    official_total = 0
    official_traceable = 0
    general_total = 0
    general_labelled = 0

    for inst in kb.instructions:
        iid = inst.get("instruction_id")
        if not iid or iid in inst_ids:
            errors.append(f"Duplicate or missing instruction_id: {iid}")
        else:
            inst_ids.add(iid)

        sid = inst.get("situation_id")
        if sid not in sit_ids:
            errors.append(f"Instruction {iid} references unknown situation_id {sid}")

        steps = inst.get("steps_uz", [])
        if not isinstance(steps, list) or len(steps) == 0:
            errors.append(f"Instruction {iid} must contain at least one step in steps_uz")

        if inst.get("review_status") not in VALID_REVIEW_STATUSES:
            errors.append(f"Instruction {iid} has invalid review_status: {inst.get('review_status')}")

        if not ISO_DATE_RE.match(str(inst.get("last_verified_at", ""))):
            errors.append(f"Instruction {iid} has invalid last_verified_at")

        is_general = bool(inst.get("is_general"))
        if is_general:
            general_total += 1
            if inst.get("general_disclaimer_uz"):
                general_labelled += 1
            else:
                errors.append(f"General instruction {iid} missing general_disclaimer_uz")
        else:
            official_total += 1
            uid = inst.get("university_id")
            if uid not in uni_ids:
                errors.append(f"Official instruction {iid} references unknown university_id {uid}")
            linked_sources = inst.get("source_ids", [])
            valid_links = [
                s_id for s_id in linked_sources
                if s_id in src_ids and kb.source_map[s_id]["university_id"] == uid
            ]
            if linked_sources and len(valid_links) == len(linked_sources):
                official_traceable += 1
            else:
                errors.append(
                    f"Official instruction {iid} has missing or mismatched source_ids: {linked_sources}"
                )

    # Every situation must have a clearly labelled general fallback recommendation
    covered_general_sits = {
        i["situation_id"] for i in kb.instructions if i.get("is_general") and i.get("university_id") is None
    }
    missing_general = sorted(sit_ids - covered_general_sits)
    if missing_general:
        errors.append(f"Situations missing general fallback recommendations: {missing_general}")

    source_completeness = (
        round(official_traceable / official_total, 4) if official_total else 0.0
    )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "metrics": {
            "universities_count": len(kb.universities),
            "situations_count": len(kb.situations),
            "sources_count": len(kb.sources),
            "instructions_total": len(kb.instructions),
            "official_instructions_count": official_total,
            "official_traceable_count": official_traceable,
            "source_reference_completeness": source_completeness,
            "general_recommendations_count": general_total,
            "general_labelled_count": general_labelled,
        },
    }
