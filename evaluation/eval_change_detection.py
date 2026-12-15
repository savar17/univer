"""Controlled change-detection & noise-filtering benchmark (N = 60 HTML page pairs)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "evaluation"))

from stats_utils import classification_metrics, mcnemar_exact_p
from univer_guide.differ import detect_change_raw_html, detect_from_html_pair


def _build_template(
    uni_title: str,
    heading: str,
    body_paragraphs: list[str],
    clock: str = "09:15:10 UZT",
    views: int = 1240,
    csrf: str = "tok_9911aabbccdd",
    ticker: str = "Yangilik: Kuzgi semestr boshlandi",
    footer_year: str = "2018-2026",
    extra_main_note: str = "",
) -> str:
    paras = "\n".join(f"<p>{p}</p>" for p in body_paragraphs)
    extra = f"<div class='meta-note'>{extra_main_note}</div>" if extra_main_note else ""
    return f"""<!DOCTYPE html>
<html lang="uz">
<head><meta charset="utf-8"><title>{uni_title}</title></head>
<body>
  <header>
    <nav>Bosh sahifa | Qabul | Talabalar | Aloqa</nav>
    <span class="live-clock">{clock}</span>
    <div class="news-ticker">{ticker}</div>
  </header>
  <main>
    <h1>{heading}</h1>
    {paras}
    {extra}
    <div class="visitor-counter">Views: {views}</div>
  </main>
  <div class="cookie-notice">Sayt cookie fayllaridan foydalanadi.</div>
  <footer>© {footer_year} {uni_title}. Server time: {clock}</footer>
  <script>window.__CSRF__ = "{csrf}";</script>
</body>
</html>"""


def generate_controlled_dataset() -> list[dict[str, Any]]:
    """Build 60 deterministic HTML page pairs: 30 substantive changes + 30 volatile noise mutations."""
    cases: list[dict[str, Any]] = []

    base_rnu_adm = _build_template(
        "RNU Fergana",
        "Qabul 2026 - Onlayn ariza",
        [
            "Hujjat topshirish oxirgi muddati: 2026-08-25.",
            "Ro'yxatdan o'tish badali: 300 EUR.",
            "Aloqa telefoni: +998 73 240 01 14, pochta: info@rnu.uz.",
            "Suhbat onlayn formatda o'tkaziladi va pasport nusxasi majburiy.",
        ],
    )
    base_fdu_rec = _build_template(
        "FarDU",
        "To'lov-kontrakt rekvizitlari",
        [
            "Bank hisob raqami va kontrakt muddati: 2026-10-01.",
            "Call-markaz telefoni: +998 73 244 44 10, pochta: fardu_info@umail.uz.",
            "Kontrakt to'lovi: 9500000 UZS.",
            "To'lov chekini fakultet dekanatiga taqdim etish talab qilinadi.",
        ],
    )
    base_fstu_dorm = _build_template(
        "FDTU",
        "Talabalar turar joyi arizasi",
        [
            "Ariza qabul qilish muddati: 2026-09-05.",
            "Yotoqxona to'lovi oyiga: 250000 UZS.",
            "Aloqa: +998 73 241 12 06, info@fstu.uz.",
            "Arizalar interaktiv xizmatlar bo'limida onlayn qabul qilinadi.",
        ],
    )

    bases = [
        ("rnu_adm", base_rnu_adm),
        ("fdu_rec", base_fdu_rec),
        ("fstu_dorm", base_fstu_dorm),
    ]

    # --- 30 TRUE SUBSTANTIVE CHANGES ---
    # 1) Deadline date edits (5 cases)
    date_edits = [
        ("rnu_adm", "2026-08-25", "2026-09-05"),
        ("rnu_adm", "2026-08-25", "2026-08-31"),
        ("fdu_rec", "2026-10-01", "2026-10-15"),
        ("fstu_dorm", "2026-09-05", "2026-09-20"),
        ("fstu_dorm", "2026-09-05", "2026-08-28"),
    ]
    for idx, (bkey, old_v, new_v) in enumerate(date_edits, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_DATE_{idx:02d}",
            "category": "deadline_date_change",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_v, new_v),
        })

    # 2) Phone / email contact edits (5 cases)
    contact_edits = [
        ("rnu_adm", "+998 73 240 01 14", "+998 73 240 01 99"),
        ("rnu_adm", "info@rnu.uz", "admissions@rnu.uz"),
        ("fdu_rec", "+998 73 244 44 10", "+998 73 244 44 87"),
        ("fdu_rec", "fardu_info@umail.uz", "qabul@fdu.uz"),
        ("fstu_dorm", "+998 73 241 12 06", "+998 95 400 00 86"),
    ]
    for idx, (bkey, old_v, new_v) in enumerate(contact_edits, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_CNT_{idx:02d}",
            "category": "contact_change",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_v, new_v),
        })

    # 3) Fee / tuition edits (5 cases)
    fee_edits = [
        ("rnu_adm", "300 EUR", "350 EUR"),
        ("rnu_adm", "300 EUR", "250 EUR"),
        ("fdu_rec", "9500000 UZS", "10500000 UZS"),
        ("fstu_dorm", "250000 UZS", "300000 UZS"),
        ("fstu_dorm", "250000 UZS", "280000 UZS"),
    ]
    for idx, (bkey, old_v, new_v) in enumerate(fee_edits, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_FEE_{idx:02d}",
            "category": "tuition_or_fee_change",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_v, new_v),
        })

    # 4) Requirement addition / removal (5 cases, 4-8 tokens)
    req_edits = [
        ("rnu_adm", "pasport nusxasi majburiy.", "pasport nusxasi hamda IELTS sertifikati majburiy."),
        ("rnu_adm", "Suhbat onlayn formatda o'tkaziladi", "Suhbat Farg'ona filialida oflayn tartibda o'tkaziladi"),
        ("fdu_rec", "dekanatiga taqdim etish talab qilinadi.", "dekanatiga hamda HEMIS tizimiga yuklash talab qilinadi."),
        ("fstu_dorm", "interaktiv xizmatlar bo'limida onlayn qabul qilinadi.", "my.gov.uz yagona davlat portali orqali qabul qilinadi."),
        ("fstu_dorm", "Talabalar turar joyi arizasi", "Talabalar turar joyi uchun yangi navbat va kvota tartibi"),
    ]
    for idx, (bkey, old_v, new_v) in enumerate(req_edits, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_REQ_{idx:02d}",
            "category": "requirement_change",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_v, new_v),
        })

    # 5) Multi-sentence policy updates (6 cases, 10-20 tokens)
    policy_additions = [
        ("rnu_adm", "<p>Yangi tartib: bahorgi semestr uchun qo'shimcha qabul bosqichi ham ochildi va hujjatlar elektron shaklda tekshiriladi.</p>"),
        ("rnu_adm", "<p>Diqqat: akademik qarzdorlikni qayta topshirish muddati semestr yakunidan keyin ikki hafta etib belgilandi.</p>"),
        ("fdu_rec", "<p>Eslatma: to'lov-kontraktni to'rt qismga bo'lib to'lash imkoniyati barcha bakalavriat kurslari uchun amal qiladi.</p>"),
        ("fdu_rec", "<p>O'zgarish: ijtimoiy himoya reyestridagi talabalar uchun yotoqxona imtiyozli navbat asosida ajratiladi.</p>"),
        ("fstu_dorm", "<p>Muhim: birinchi kurs talabalari uchun joylashish jarayoni tyutorlar ishtirokida avgust oxirida boshlanadi.</p>"),
        ("fstu_dorm", "<p>Yangilanish: masofaviy ta'lim LMS platformasiga kirish faqat HEMIS paroli bilan birlashtirildi.</p>"),
    ]
    for idx, (bkey, addition) in enumerate(policy_additions, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_POL_{idx:02d}",
            "category": "policy_paragraph_update",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace("</main>", f"{addition}</main>"),
        })

    # 6) bitta so'zli o'zgarishlar (masalan majburiy -> ixtiyoriy), thresholdni sinash uchun
    subtle_edits = [
        ("rnu_adm", "majburiy", "ixtiyoriy"),
        ("rnu_adm", "onlayn", "oflayn"),
        ("fdu_rec", "talab qilinadi", "talab qilinmaydi"),
        ("fstu_dorm", "onlayn", "shaxsan"),
    ]
    for idx, (bkey, old_v, new_v) in enumerate(subtle_edits, 1):
        bhtml = dict(bases)[bkey]
        cases.append({
            "case_id": f"POS_SUB_{idx:02d}",
            "category": "subtle_single_word_policy_flip",
            "expected_changed": True,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_v, new_v, 1),
        })

    # --- 30 NON-SUBSTANTIVE VOLATILE NOISE MUTATIONS ---
    # 1) Dynamic clock / timestamp updates (5 cases)
    clocks = ["11:42:05 UZT", "14:05:59 UZT", "18:30:00 UTC", "23:59:11 EET", "08:01:44 AM"]
    for idx, clk in enumerate(clocks, 1):
        bkey, bhtml = bases[(idx - 1) % 3]
        cases.append({
            "case_id": f"NEG_CLK_{idx:02d}",
            "category": "noise_clock_timestamp",
            "expected_changed": False,
            "old_html": bhtml,
            "new_html": bhtml.replace("09:15:10 UZT", clk),
        })

    # 2) Visitor counter increments (5 cases)
    for idx, views in enumerate([1245, 2980, 14500, 99812, 4123], 1):
        bkey, bhtml = bases[(idx - 1) % 3]
        cases.append({
            "case_id": f"NEG_VWS_{idx:02d}",
            "category": "noise_visitor_counter",
            "expected_changed": False,
            "old_html": bhtml,
            "new_html": bhtml.replace("Views: 1240", f"Views: {views}"),
        })

    # 3) CSRF / nonce script token rotation (5 cases)
    for idx, tok in enumerate(["tok_aaaa1111bbbb", "tok_cccc2222dddd", "tok_eeee3333ffff", "tok_1234567890ab", "tok_fedcba098765"], 1):
        bkey, bhtml = bases[(idx - 1) % 3]
        cases.append({
            "case_id": f"NEG_CSRF_{idx:02d}",
            "category": "noise_csrf_script_token",
            "expected_changed": False,
            "old_html": bhtml,
            "new_html": bhtml.replace("tok_9911aabbccdd", tok),
        })

    # 4) Header news ticker / banner rotation (5 cases)
    tickers = [
        "E'lon: Sport haftaligi bo'lib o'tadi",
        "Yangilik: Konferensiya fotogalereyasi joylandi",
        "Tabrik: Mustaqillik bayrami muborak",
        "E'lon: Kutubxona ko'rgazmasi ochildi",
        "Yangilik: Talabalar klubi uchrashuvi",
    ]
    for idx, tkr in enumerate(tickers, 1):
        bkey, bhtml = bases[(idx - 1) % 3]
        cases.append({
            "case_id": f"NEG_TKR_{idx:02d}",
            "category": "noise_header_ticker",
            "expected_changed": False,
            "old_html": bhtml,
            "new_html": bhtml.replace("Yangilik: Kuzgi semestr boshlandi", tkr),
        })

    # 5) Footer copyright / cookie notice / HTML whitespace formatting (5 cases)
    footer_muts = [
        ("2018-2026", "2018-2027"),
        ("Sayt cookie fayllaridan foydalanadi.", "Cookie sozlamalarini istalgan vaqtda o'zgartirishingiz mumkin."),
        ("<p>", "<p class='body-text'>"),
        ("<h1>", "<h1 id='page-title'>"),
        ("</p>\n<p>", "</p>\n\n   <p>"),
    ]
    for idx, (old_s, new_s) in enumerate(footer_muts, 1):
        bkey, bhtml = bases[(idx - 1) % 3]
        cases.append({
            "case_id": f"NEG_FMT_{idx:02d}",
            "category": "noise_footer_cookie_markup",
            "expected_changed": False,
            "old_html": bhtml,
            "new_html": bhtml.replace(old_s, new_s),
        })

    # 6) Subtle in-main non-substantive UI counter/label noise (5 cases — tests threshold filtering!)
    in_main_noise = [
        ("Sahifa 1", "Sahifa 2"),
        ("Ko'rishlar: 120", "Ko'rishlar: 148"),
        ("Print", "Chop"),
        ("Share", "Ulashish"),
        ("Menu", "Menyu"),
    ]
    for idx, (old_lbl, new_lbl) in enumerate(in_main_noise, 1):
        bkey = bases[(idx - 1) % 3][0]
        old_h = _build_template(
            "Test OTM",
            "Qabul bo'limi",
            ["Hujjatlar onlayn qabul qilinadi va muddat 2026-08-25."],
            extra_main_note=old_lbl,
        )
        new_h = _build_template(
            "Test OTM",
            "Qabul bo'limi",
            ["Hujjatlar onlayn qabul qilinadi va muddat 2026-08-25."],
            extra_main_note=new_lbl,
        )
        cases.append({
            "case_id": f"NEG_UIN_{idx:02d}",
            "category": "noise_in_main_ui_label",
            "expected_changed": False,
            "old_html": old_h,
            "new_html": new_h,
        })

    return cases


def run_change_detection_evaluation(results_dir: Path) -> dict[str, Any]:
    cases = generate_controlled_dataset()
    y_true = [c["expected_changed"] for c in cases]

    # oddiy html hash bilan solishtiramiz, shovqin bo'lsa baribir trigger beradi
    pred_baseline = [detect_change_raw_html(c["old_html"], c["new_html"]).changed for c in cases]
    metrics_baseline = classification_metrics(y_true, pred_baseline)

    # Sensitivity sweep across thresholds with and without entity guard
    thresholds = [1, 2, 3, 5, 10, 20]
    sweep_rows: list[dict[str, Any]] = []
    best_default_preds: list[bool] = []
    best_default_metrics: dict[str, Any] = {}

    for use_guard in (False, True):
        for t in thresholds:
            preds = [
                detect_from_html_pair(
                    c["old_html"],
                    c["new_html"],
                    min_changed_tokens=t,
                    use_entity_guard=use_guard,
                ).changed
                for c in cases
            ]
            m = classification_metrics(y_true, preds)
            # Paired McNemar test vs Baseline A (correctness indicator)
            b_disc = sum(
                1 for yt, pb, pp in zip(y_true, pred_baseline, preds)
                if (pb == yt) and (pp != yt)
            )
            c_disc = sum(
                1 for yt, pb, pp in zip(y_true, pred_baseline, preds)
                if (pb != yt) and (pp == yt)
            )
            p_mcnemar = mcnemar_exact_p(b_disc, c_disc)

            row = {
                "detector": "normalized_with_entity_guard" if use_guard else "normalized_no_entity_guard",
                "min_changed_tokens": t,
                "use_entity_guard": use_guard,
                "tp": m["tp"],
                "fp": m["fp"],
                "tn": m["tn"],
                "fn": m["fn"],
                "precision": m["precision"]["rate"],
                "precision_ci_low": m["precision"]["ci_low"],
                "precision_ci_high": m["precision"]["ci_high"],
                "recall": m["recall"]["rate"],
                "recall_ci_low": m["recall"]["ci_low"],
                "recall_ci_high": m["recall"]["ci_high"],
                "f1": m["f1"],
                "false_alert_rate": m["false_alert_rate"]["rate"],
                "missed_change_rate": m["missed_change_rate"]["rate"],
                "accuracy": m["accuracy"]["rate"],
                "accuracy_ci_low": m["accuracy"]["ci_low"],
                "accuracy_ci_high": m["accuracy"]["ci_high"],
                "mcnemar_b_baseline_only_correct": b_disc,
                "mcnemar_c_proposed_only_correct": c_disc,
                "mcnemar_p_vs_baseline": p_mcnemar,
            }
            sweep_rows.append(row)

            if use_guard and t == 3:
                best_default_preds = preds
                best_default_metrics = m

    # Per-category breakdown for default Proposed Detector B (t=3, entity_guard=True)
    by_category: dict[str, dict[str, int]] = {}
    for c, pred in zip(cases, best_default_preds):
        cat = c["category"]
        bucket = by_category.setdefault(cat, {"total": 0, "correct": 0, "fp": 0, "fn": 0})
        bucket["total"] += 1
        if pred == c["expected_changed"]:
            bucket["correct"] += 1
        elif pred and not c["expected_changed"]:
            bucket["fp"] += 1
        elif (not pred) and c["expected_changed"]:
            bucket["fn"] += 1

    default_b = sum(
        1 for yt, pb, pp in zip(y_true, pred_baseline, best_default_preds)
        if (pb == yt) and (pp != yt)
    )
    default_c = sum(
        1 for yt, pb, pp in zip(y_true, pred_baseline, best_default_preds)
        if (pb != yt) and (pp == yt)
    )

    summary = {
        "n_pairs": len(cases),
        "n_positive_substantive": sum(1 for y in y_true if y),
        "n_negative_noise": sum(1 for y in y_true if not y),
        "baseline_raw_html": metrics_baseline,
        "proposed_default_t3_entity_guard": {
            **best_default_metrics,
            "min_changed_tokens": 3,
            "use_entity_guard": True,
            "mcnemar_vs_baseline": {
                "b_baseline_only_correct": default_b,
                "c_proposed_only_correct": default_c,
                "exact_p_value": mcnemar_exact_p(default_b, default_c),
            },
        },
        "category_breakdown_default": by_category,
        "sensitivity_sweep": sweep_rows,
    }

    results_dir.mkdir(parents=True, exist_ok=True)
    with (results_dir / "change_detection_eval.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    with (results_dir / "change_detection_sweep.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(sweep_rows[0].keys()))
        writer.writeheader()
        writer.writerows(sweep_rows)

    return summary


if __name__ == "__main__":
    out = run_change_detection_evaluation(ROOT / "results")
    print(json.dumps({k: v for k, v in out.items() if k != "sensitivity_sweep"}, indent=2))
