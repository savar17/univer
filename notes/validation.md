# Executed Validation & Evaluation Summary

- **Execution Date:** `2026-12-14`
- **Python Runtime:** `Python 3.14.6` (local verification); GitHub Actions CI configured with `Python 3.13` for mature `lxml` binary wheel availability.
- **Automated Verification Suite (`tests/`):** `14 / 14` tests PASSED (`0.77 s`) via `python -m unittest discover -s tests -v`.
- **Schema & Traceability Validator (`univer_guide.cli validate`):** `valid = true`, `0` errors (`3` Fergana universities, `10` situations, `30` verified official sources, `22` official instructions with `100.0%` source-reference completeness, `10` clearly labelled general recommendations).

---

## 1. Predefined Student Scenarios & Traceability (`results/scenario_eval.json`, `N = 36`)
- **Correct scenario routing:** `36 / 36` (**100.0%**, 95% Wilson CI `[90.36%, 100.00%]`).
  - Matrix navigation (`3 universities x 10 situations`): `22` prioritized university-specific official routes + `8` clearly labelled general-recommendation fallback routes (`0` cross-university leaks).
  - Uzbek keyword search & default-university routing: `6 / 6` passed (RNU Fergana Branch correctly selected by default).
- **Source-reference completeness:** `22 / 22` official instructions (**100.0%**, 95% Wilson CI `[85.13%, 100.00%]`) carry valid `source_url`, `source_type`, `date_captured`, and `last_verified_at`.

---

## 2. Controlled Change-Detection & Threshold Sensitivity (`results/change_detection_eval.json`, `N = 60`)

| Configuration | TP | FP | TN | FN | Precision (95% CI) | Recall (95% CI) | F1 | False-Alert Rate | Accuracy (95% CI) | McNemar `p` vs Baseline |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Baseline A: Raw HTML SHA-256 | 30 | 30 | 0 | 0 | 0.500 (0.377-0.623) | 1.000 (0.887-1.000) | 0.667 | 1.000 | 0.500 (0.377-0.623) | Reference |
| Normalized, No Entity Guard (`t=3`) | 13 | 0 | 30 | 17 | 1.000 (0.772-1.000) | 0.433 (0.274-0.608) | 0.605 | 0.000 | 0.717 (0.592-0.815) | `0.0789` (n.s.) |
| Normalized + Entity Guard (`t=1`) | 30 | 4 | 26 | 0 | 0.882 (0.734-0.953) | 1.000 (0.887-1.000) | 0.938 | 0.133 | 0.933 (0.841-0.974) | `3.00e-08` |
| **Proposed Default: Normalized + Entity Guard (`t=3`)** | **26** | **0** | **30** | **4** | **1.000 (0.871-1.000)** | **0.867 (0.703-0.947)** | **0.929** | **0.000** | **0.933 (0.841-0.974)** | **`6.16e-06`** |
| Normalized + Entity Guard (`t=5`) | 23 | 0 | 30 | 7 | 1.000 (0.857-1.000) | 0.767 (0.591-0.882) | 0.868 | 0.000 | 0.883 (0.778-0.942) | `1.91e-04` |
| Normalized + Entity Guard (`t=10`) | 21 | 0 | 30 | 9 | 1.000 (0.845-1.000) | 0.700 (0.521-0.833) | 0.824 | 0.000 | 0.850 (0.739-0.919) | `1.07e-03` |

### Key Analytical Findings & Honest Limitations
1. **Noise Reduction:** Baseline raw-HTML hashing produced a `100.0%` false-alert rate (`30/30`) on dynamic university templates (live clocks, visitor counters, CSRF tokens, news tickers, markup tweaks). Proposed Detector B (`t=3`, Entity Guard) reduced false alerts to `0.0%` (`0/30`, McNemar exact `p = 6.16e-06`).
2. **Ablation Effect of Factual-Entity Guard:** Removing the Entity Guard at `t=3` caused Recall to drop by `43.3` percentage points (`0.867` to `0.433`) because critical deadline, phone, email, and fee updates often alter only 1-2 tokens.
3. **Error Analysis of the 4 Missed Changes (FN = 4):** All 4 false negatives at `t=3` belong to the intentional `subtle_single_word_policy_flip` category (1-word non-entity reversals such as `"majburiy"` to `"ixtiyoriy"`). Lowering the threshold to `t=1` recovers all 4 cases (`Recall = 1.000`), at the cost of `13.3%` false alerts (`4/30`) from 1-token in-main UI label shifts (`Sahifa 1` -> `Sahifa 2`, `Print` -> `Chop`). This defines the exact precision-recall switch-point (`t = 1` vs `t = 2..3`).

---

## 3. Controlled Fault-Injection & Snapshot Retention (`results/failure_eval.json`, `N = 24`)
- **Overall trial pass rate:** `24 / 24` (**100.0%**, 95% Wilson CI `[86.20%, 100.00%]`).
- **Fault detection & exact categorization (`n = 22` faults):** `22 / 22` (**100.0%**, 95% Wilson CI `[85.13%, 100.00%]`) across HTTP 404, 403, 500, 502, 503, read timeout, TCP connection refused, empty response body, malformed non-HTML text, and binary PDF content-type responses.
- **Last-known-good snapshot retention on failure:** `22 / 22` (**100.0%**, 95% Wilson CI `[85.13%, 100.00%]`) with zero corruption of verified snapshots or published instructions.
- **Observed local HTTP latency range:** `min = 3.92 ms`, `median = 4.60 ms`, `max = 2051.14 ms`.

---

## 4. Live GitHub Actions Monitoring Runs
- **Run 1 (`2026-12-15T20:38:51Z`, commit `d0362f0`, initial 26-URL inventory):**
  - `16 / 26` (`61.5%`) URLs returned HTTP `200 OK` and initialized verified baseline snapshots (`12 / 12` RNU `rnu.uz`+`rnu.lv` pages, `1 / 8` FerSU `fdu.uz/`, `3 / 6` FSTU `fstu.uz/`, `lms.fstu.uz/`, `raqamli.fstu.uz/`).
  - Observed live latency on `rnu.uz` reached `15,433 ms` (`min = 481.8 ms`, `max = 15,433.1 ms` across healthy responses), validating the need to raise `monitor.yml` timeout from `20 s` to `30 s`.
  - `10 / 26` URLs (`7` legacy `fdu.uz/uz/pages/...` paths and `3` legacy `fstu.uz/uz/menu/...` paths) returned HTTP `404 Not Found`. The pipeline logged all `10` failures accurately (`http_404`) and flagged affected instructions as `source_unavailable`.
- **Remediation (`2026-12-15`):** Replaced all `10` outdated `404` URLs with live current navigation URLs extracted directly from `fdu.uz`, `fstu.uz`, and `rnu.uz` (expanding the corpus to `30` verified public pages: `15` RNU, `8` FerSU, `7` FSTU), raised timeout to `30 s`, and configured nightly execution (`0 22 * * *` UTC) with automatic GitHub Pages redeploy.
- **Run 2 (`2026-12-15T22:09:38Z`, commit `52a12dc`, updated 30-URL inventory):**
  - **HTTP reachability:** `30 / 30` (`100.0%`) returned HTTP `200 OK`.
  - **Successful content extraction:** `28 / 30` (`93.3%`, 95% Wilson CI `[78.68%, 98.15%]`): `14` unchanged (including `src_rnu_admission_form`, where a 1-token change with `similarity_ratio = 0.9947` was correctly suppressed below `t=3`), `13` new baselines initialized (`15/15` RNU, `7/7` FSTU, `6/8` FerSU), and `1` substantive change queued in `data/reports/review_queue.json` (`src_rnu_programmes`, `97` changed tokens, `similarity_ratio = 0.6347`, flagging `inst_rnu_admission` and `inst_rnu_mobility` as `review_required` without overwriting published steps).
  - **Observed live edge-case failures (`2 / 30`):** `https://unilibrary.uz/universities/28` returned HTTP `200` with `empty_extracted_text` (JavaScript client-rendered SPA), and `https://fdu.uz/yangiliklar_yangilik_va_elonlar` returned HTTP `200` with `oversized_content` (exceeded `2,097,152` bytes safety cap). Both are documented honestly in Chapter 4 as system limitations and future work.
  - **Live latency range across 28 extracted pages:** `min = 269.1 ms`, `median = 1,815.6 ms`, `max = 13,456.8 ms`.
