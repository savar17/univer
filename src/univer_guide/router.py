"""Deterministic guidance routing and university-prioritized search (zero generative AI)."""

from __future__ import annotations

from typing import Any

from univer_guide.schema import KnowledgeBase


def get_default_university_id(kb: KnowledgeBase) -> str:
    """Return the default prioritized university_id (RNU Fergana Branch)."""
    # agar universitet tanlanmasa, default RNU Farg'ona chiqadi
    for uni in sorted(kb.universities, key=lambda item: item.get("priority", 99)):
        if uni.get("is_default"):
            return uni["university_id"]
    return kb.universities[0]["university_id"]


def route_guidance(
    kb: KnowledgeBase,
    university_id: str | None,
    situation_id: str,
    review_flags: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve guidance for a (university, situation) request deterministically.

    Rules:
      1. If university_id is None, select the default university (RNU Fergana).
      2. Prioritize official university-specific instructions for the selected university.
      3. Resolve full source reference metadata (URL, title, verification date) for each official card.
      4. Attach the clearly labelled general recommendation as supplementary guidance,
         or as the primary fallback when no university-specific instruction exists.
      5. Never mix another university's official instructions into the selected university's primary slot.
    """
    selected_uid = university_id or get_default_university_id(kb)
    if selected_uid not in kb.university_map:
        raise ValueError(f"Unknown university_id: {selected_uid}")
    if situation_id not in kb.situation_map:
        raise ValueError(f"Unknown situation_id: {situation_id}")

    flags = review_flags or {}
    source_map = kb.source_map

    official_cards: list[dict[str, Any]] = []
    general_cards: list[dict[str, Any]] = []

    for inst in kb.instructions:
        if inst["situation_id"] != situation_id:
            continue
        card = dict(inst)
        effective_status = flags.get(inst["instruction_id"], inst.get("review_status", "verified"))
        card["review_status"] = effective_status

        # boshqa unining rasmiy yo'riqnomasi aralashib ketmasligi kerak
        if not inst.get("is_general") and inst.get("university_id") == selected_uid:
            card["badge_uz"] = "Rasmiy OTM yo'riqnomasi"
            card["sources"] = [
                {
                    "source_id": sid,
                    "title": source_map[sid]["title"],
                    "source_url": source_map[sid]["source_url"],
                    "source_type": source_map[sid]["source_type"],
                    "date_captured": source_map[sid]["date_captured"],
                }
                for sid in inst.get("source_ids", [])
                if sid in source_map
            ]
            official_cards.append(card)
        elif inst.get("is_general") and inst.get("university_id") in (None, selected_uid):
            card["badge_uz"] = "Umumiy tavsiya"
            card["sources"] = []
            general_cards.append(card)

    has_university_specific = len(official_cards) > 0
    primary_mode = "university_official" if has_university_specific else "general_fallback"

    return {
        "university": kb.university_map[selected_uid],
        "situation": kb.situation_map[situation_id],
        "primary_mode": primary_mode,
        "has_university_specific": has_university_specific,
        "official_instructions": official_cards,
        "general_recommendations": general_cards,
        "ordered_results": official_cards + general_cards,
    }


def search_situations(kb: KnowledgeBase, query: str) -> list[dict[str, Any]]:
    """Deterministic keyword search across Uzbek/English situation titles and keywords."""
    # oddiy qidiruv, hozircha shu yetadi
    cleaned = query.strip().lower()
    if not cleaned:
        return sorted(kb.situations, key=lambda s: s.get("order", 99))

    tokens = [tok for tok in cleaned.split() if tok]
    scored: list[tuple[int, dict[str, Any]]] = []
    for sit in kb.situations:
        haystack = " ".join(
            [
                sit.get("title_uz", ""),
                sit.get("title_en", ""),
                sit.get("summary_uz", ""),
                " ".join(sit.get("keywords_uz", [])),
            ]
        ).lower()
        score = sum(1 for tok in tokens if tok in haystack)
        if score > 0:
            scored.append((score, sit))

    scored.sort(key=lambda pair: (-pair[0], pair[1].get("order", 99)))
    return [pair[1] for pair in scored]
