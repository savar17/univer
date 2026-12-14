"""Change detection engine comparing naive raw-HTML hashing against normalized semantic diffing."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any

from univer_guide.extractor import ExtractedPage, extract_and_normalize

TOKEN_RE = re.compile(r"[A-Za-z0-9\u0400-\u04FF'’`]+")


@dataclass
class DiffResult:
    """Structured output of a change-detection comparison."""

    changed: bool
    reason: str
    similarity_ratio: float
    changed_tokens: int
    entity_changes: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    diff_preview: str = ""


def _tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in TOKEN_RE.findall(text)]


def compute_token_delta(old_text: str, new_text: str) -> tuple[int, float]:
    """Return (changed_token_count, similarity_ratio) between two normalized texts."""
    old_tokens = _tokenize(old_text)
    new_tokens = _tokenize(new_text)
    if not old_tokens and not new_tokens:
        return 0, 1.0
    matcher = difflib.SequenceMatcher(None, old_tokens, new_tokens)
    changed_count = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed_count += max(i2 - i1, j2 - j1)
    return changed_count, round(matcher.ratio(), 4)


def compare_factual_entities(
    old_entities: dict[str, list[str]],
    new_entities: dict[str, list[str]],
) -> dict[str, dict[str, list[str]]]:
    """Identify added or removed factual entities (dates, phones, emails, fees)."""
    changes: dict[str, dict[str, list[str]]] = {}
    for key in ("phones", "emails", "dates", "fees"):
        old_set = set(old_entities.get(key, []))
        new_set = set(new_entities.get(key, []))
        added = sorted(new_set - old_set)
        removed = sorted(old_set - new_set)
        if added or removed:
            changes[key] = {"added": added, "removed": removed}
    return changes


def build_diff_preview(old_text: str, new_text: str, max_lines: int = 16) -> str:
    """Create a concise unified diff preview for human review."""
    diff_lines = list(
        difflib.unified_diff(
            old_text.splitlines(),
            new_text.splitlines(),
            fromfile="previous_verified",
            tofile="fetched_candidate",
            lineterm="",
            n=1,
        )
    )
    return "\n".join(diff_lines[:max_lines])


def detect_change_raw_html(old_html: str, new_html: str) -> DiffResult:
    """Baseline A: naive SHA-256 comparison of raw HTML bytes/strings."""
    old_page = extract_and_normalize(old_html)
    new_page = extract_and_normalize(new_html)
    changed = old_page.raw_sha256 != new_page.raw_sha256
    changed_tokens, sim = compute_token_delta(old_page.normalized_text, new_page.normalized_text)
    return DiffResult(
        changed=changed,
        reason="raw_html_hash_changed" if changed else "identical_raw_html",
        similarity_ratio=sim,
        changed_tokens=changed_tokens,
        diff_preview="" if not changed else build_diff_preview(old_page.normalized_text, new_page.normalized_text),
    )


def detect_change_normalized(
    old_page: ExtractedPage,
    new_page: ExtractedPage,
    min_changed_tokens: int = 3,
    use_entity_guard: bool = True,
) -> DiffResult:
    """Proposed Detector B: CSS-scoped normalized diff with optional factual-entity guard.

    A change is flagged if:
      1. `use_entity_guard` is True and any date, phone number, email, or fee changed, OR
      2. `changed_tokens >= min_changed_tokens`.
    """
    if old_page.normalized_sha256 == new_page.normalized_sha256:
        return DiffResult(
            changed=False,
            reason="normalized_hash_identical",
            similarity_ratio=1.0,
            changed_tokens=0,
        )

    entity_changes = compare_factual_entities(old_page.factual_entities, new_page.factual_entities)
    changed_tokens, sim = compute_token_delta(old_page.normalized_text, new_page.normalized_text)

    if use_entity_guard and entity_changes:
        return DiffResult(
            changed=True,
            reason="factual_entity_changed",
            similarity_ratio=sim,
            changed_tokens=changed_tokens,
            entity_changes=entity_changes,
            diff_preview=build_diff_preview(old_page.normalized_text, new_page.normalized_text),
        )

    if changed_tokens >= min_changed_tokens:
        return DiffResult(
            changed=True,
            reason="substantive_text_changed",
            similarity_ratio=sim,
            changed_tokens=changed_tokens,
            entity_changes=entity_changes,
            diff_preview=build_diff_preview(old_page.normalized_text, new_page.normalized_text),
        )

    return DiffResult(
        changed=False,
        reason="below_change_threshold",
        similarity_ratio=sim,
        changed_tokens=changed_tokens,
        entity_changes=entity_changes,
    )


def detect_from_html_pair(
    old_html: str,
    new_html: str,
    css_selector: str = "main, article, .entry-content, .content, body",
    strip_selectors: list[str] | None = None,
    min_changed_tokens: int = 3,
    use_entity_guard: bool = True,
) -> DiffResult:
    """Convenience wrapper comparing two raw HTML strings via Proposed Detector B."""
    old_page = extract_and_normalize(old_html, css_selector=css_selector, strip_selectors=strip_selectors)
    new_page = extract_and_normalize(new_html, css_selector=css_selector, strip_selectors=strip_selectors)
    return detect_change_normalized(
        old_page,
        new_page,
        min_changed_tokens=min_changed_tokens,
        use_entity_guard=use_entity_guard,
    )
