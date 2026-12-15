"""Automated tests for HTML extraction, volatile-noise normalization, and change detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from univer_guide.differ import detect_change_raw_html, detect_from_html_pair
from univer_guide.extractor import extract_and_normalize

BASE_HTML = """<!DOCTYPE html>
<html>
<head><title>RNU Fergana Admission</title></head>
<body>
  <header><nav>Home | Admission | Contacts</nav><span class="live-clock">10:15:22 UZT</span></header>
  <main>
    <h1>Qabul 2026</h1>
    <p>Hujjat topshirish muddati: 2026-08-25.</p>
    <p>Aloqa telefoni: +998 73 240 01 14, pochta: info@rnu.uz.</p>
    <p>Ro'yxatdan o'tish badali: 300 EUR.</p>
    <div class="visitor-counter">Views: 14231</div>
  </main>
  <footer>© 2018-2026 RNU Fergana. Server time: 10:15:22</footer>
  <script>var csrf_token = "abcd1234efgh5678";</script>
</body>
</html>"""


class TestExtractorAndDiffer(unittest.TestCase):
    def test_volatile_noise_causes_raw_alert_but_not_normalized_alert(self) -> None:
        noisy_html = (
            BASE_HTML.replace("10:15:22", "18:49:03")
            .replace("Views: 14231", "Views: 15999")
            .replace("abcd1234efgh5678", "zzzz9999yyyy1111")
            .replace("2018-2026", "2018-2027")
        )
        raw_res = detect_change_raw_html(BASE_HTML, noisy_html)
        norm_res = detect_from_html_pair(BASE_HTML, noisy_html, min_changed_tokens=3)
        self.assertTrue(raw_res.changed)
        self.assertFalse(norm_res.changed)

    def test_single_deadline_date_edit_is_detected_by_entity_guard(self) -> None:
        updated_html = BASE_HTML.replace("2026-08-25", "2026-09-05")
        norm_res = detect_from_html_pair(BASE_HTML, updated_html, min_changed_tokens=5, use_entity_guard=True)
        self.assertTrue(norm_res.changed)
        self.assertEqual(norm_res.reason, "factual_entity_changed")
        self.assertIn("dates", norm_res.entity_changes)

    def test_phone_number_change_is_detected(self) -> None:
        updated_html = BASE_HTML.replace("+998 73 240 01 14", "+998 73 240 99 99")
        norm_res = detect_from_html_pair(BASE_HTML, updated_html, min_changed_tokens=5, use_entity_guard=True)
        self.assertTrue(norm_res.changed)
        self.assertIn("phones", norm_res.entity_changes)

    def test_extracts_all_entity_types(self) -> None:
        page = extract_and_normalize(BASE_HTML)
        self.assertIn("+998 73 240 01 14", page.factual_entities["phones"])
        self.assertIn("info@rnu.uz", page.factual_entities["emails"])
        self.assertIn("2026-08-25", page.factual_entities["dates"])
        self.assertTrue(any("300 eur" in fee for fee in page.factual_entities["fees"]))


if __name__ == "__main__":
    unittest.main()
