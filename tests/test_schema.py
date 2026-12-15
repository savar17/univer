"""Automated tests for knowledge base schema and source-reference completeness."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from univer_guide.schema import load_knowledge_base, validate_knowledge_base


class TestKnowledgeBaseSchema(unittest.TestCase):
    def setUp(self) -> None:
        self.kb = load_knowledge_base(ROOT / "data")

    def test_knowledge_base_is_valid(self) -> None:
        report = validate_knowledge_base(self.kb)
        self.assertTrue(report["valid"], f"Validation errors: {report['errors']}")
        self.assertEqual(report["metrics"]["universities_count"], 3)
        self.assertEqual(report["metrics"]["situations_count"], 10)
        self.assertGreaterEqual(report["metrics"]["sources_count"], 20)
        self.assertLessEqual(report["metrics"]["sources_count"], 30)
        self.assertEqual(report["metrics"]["source_reference_completeness"], 1.0)

    def test_rnu_fergana_is_default_and_highest_priority(self) -> None:
        rnu = self.kb.university_map["rnu_fergana"]
        self.assertTrue(rnu["is_default"])
        self.assertEqual(rnu["priority"], 1)
        rnu_sources = [s for s in self.kb.sources if s["university_id"] == "rnu_fergana"]
        self.assertGreaterEqual(len(rnu_sources), 10)

    def test_every_general_recommendation_has_explicit_disclaimer(self) -> None:
        generals = [i for i in self.kb.instructions if i.get("is_general")]
        self.assertEqual(len(generals), 10)
        for item in generals:
            self.assertTrue(item.get("general_disclaimer_uz"))
            self.assertEqual(item.get("source_ids"), [])


if __name__ == "__main__":
    unittest.main()
