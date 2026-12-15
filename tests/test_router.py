"""Automated tests for deterministic student guidance routing and prioritization."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from univer_guide.router import get_default_university_id, route_guidance, search_situations
from univer_guide.schema import load_knowledge_base


class TestGuidanceRouter(unittest.TestCase):
    def setUp(self) -> None:
        self.kb = load_knowledge_base(ROOT / "data")

    def test_default_university_is_rnu_fergana(self) -> None:
        self.assertEqual(get_default_university_id(self.kb), "rnu_fergana")

    def test_prioritizes_selected_university_official_instruction(self) -> None:
        result = route_guidance(self.kb, "rnu_fergana", "admission")
        self.assertEqual(result["primary_mode"], "university_official")
        self.assertTrue(result["has_university_specific"])
        self.assertEqual(result["ordered_results"][0]["instruction_id"], "inst_rnu_admission")
        self.assertEqual(result["ordered_results"][0]["badge_uz"], "Rasmiy OTM yo'riqnomasi")
        self.assertGreaterEqual(len(result["ordered_results"][0]["sources"]), 1)
        # Supplementary general recommendation follows after official card
        self.assertTrue(result["ordered_results"][-1]["is_general"])
        self.assertEqual(result["ordered_results"][-1]["badge_uz"], "Umumiy tavsiya")

    def test_fallback_to_clearly_labelled_general_recommendation(self) -> None:
        # rnu da alohida yotoqxona sahifasi yo'q, shunga umumiy tavsiya chiqishi kerak
        result = route_guidance(self.kb, "rnu_fergana", "dormitory")
        self.assertEqual(result["primary_mode"], "general_fallback")
        self.assertFalse(result["has_university_specific"])
        self.assertEqual(len(result["official_instructions"]), 0)
        self.assertEqual(len(result["general_recommendations"]), 1)
        self.assertEqual(result["ordered_results"][0]["instruction_id"], "gen_dormitory")
        self.assertEqual(result["ordered_results"][0]["badge_uz"], "Umumiy tavsiya")

    def test_never_leaks_other_university_instructions(self) -> None:
        result = route_guidance(self.kb, "fstu", "scholarships")
        self.assertEqual(result["primary_mode"], "general_fallback")
        for card in result["ordered_results"]:
            self.assertIn(card["university_id"], (None, "fstu"))

    def test_review_flag_propagation(self) -> None:
        result = route_guidance(
            self.kb,
            "rnu_fergana",
            "tuition_contract",
            review_flags={"inst_rnu_tuition": "review_required"},
        )
        self.assertEqual(result["official_instructions"][0]["review_status"], "review_required")

    def test_uzbek_keyword_search(self) -> None:
        hits = search_situations(self.kb, "yotoqxona")
        self.assertEqual(hits[0]["situation_id"], "dormitory")
        hits_hemis = search_situations(self.kb, "hemis")
        self.assertEqual(hits_hemis[0]["situation_id"], "schedule_portal")
        hits_erasmus = search_situations(self.kb, "erasmus")
        self.assertEqual(hits_erasmus[0]["situation_id"], "transfer_mobility")


if __name__ == "__main__":
    unittest.main()
