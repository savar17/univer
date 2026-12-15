# Controlled Experiment Setup

## 1. Predefined Student Scenario & Traceability Evaluation (`evaluation/eval_scenarios.py`)
- **Sample size:** `N = 36` scenarios:
  - 30 full matrix combinations (`3 universities x 10 situations`), verifying exact primary mode (`22` university-official routes and `8` general-recommendation fallbacks), zero cross-university leakage, badge labelling, and source-reference completeness.
  - 6 Uzbek keyword search and default-university scenarios (`yotoqxona`, `erasmus`, `rekvizit`, `hemis`, `unilibrary`, `qabul`).
- **Uncertainty measure:** Exact 95% Wilson score confidence intervals for routing accuracy and source-reference completeness.

## 2. Controlled Change-Detection & Threshold Sensitivity Benchmark (`evaluation/eval_change_detection.py`)
- **Sample size:** `N = 60` controlled HTML page pairs modeled on Fergana university portal layouts:
  - **30 substantive changes:** deadline date edits (5), phone/email changes (5), tuition/fee edits (5), requirement additions/removals (5), multi-sentence policy revisions (6), and subtle 1-word non-entity policy reversals (4, included intentionally to evaluate genuine recall limits).
  - **30 volatile non-substantive mutations:** live clock/timestamps (5), visitor counters (5), CSRF/script tokens (5), rotating header news tickers (5), footer copyright/cookie/markup formatting changes (5), and 1-token in-main UI label shifts (5).
- **Compared Detectors:**
  - **Baseline A:** Raw HTML SHA-256 hash comparison.
  - **Proposed Detector B (Ablation without Entity Guard):** CSS-scoped normalized text diff across `min_changed_tokens in {1, 2, 3, 5, 10, 20}`.
  - **Proposed Detector B (With Factual-Entity Guard, default `t = 3`):** Same normalized diff plus deterministic date/phone/email/fee entity comparison across `min_changed_tokens in {1, 2, 3, 5, 10, 20}`.
- **Statistical Rigor:** Precision, Recall, F1, False-Alert Rate, Missed-Change Rate, and Accuracy with 95% Wilson confidence intervals, plus paired exact two-sided McNemar test comparing Proposed Detector B against Baseline A.

## 3. Controlled Fault-Injection & Snapshot-Retention Experiment (`evaluation/eval_failures.py`)
- **Sample size:** `N = 24` live local HTTP trials against a dedicated Python `ThreadingHTTPServer`:
  - 22 injected failures: HTTP 404 (4), HTTP 403 (2), HTTP 500/502/503 (4), read timeout (3), TCP connection refused on closed port (2), empty response body (3), malformed non-HTML text (2), non-HTML binary PDF content type (2).
  - 2 healthy 200 OK unchanged control checks.
- **Measured outcomes:** Fault detection and categorization accuracy, last-known-good snapshot retention rate (95% Wilson CI), and observed latency range (min, median, max in milliseconds).
