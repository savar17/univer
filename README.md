# Fergana Student Support Guide (`univer`)

Web-based Uzbek-language student support guide with automated monitoring of official public university sources in Fergana, Uzbekistan.

Developed as the prototype for the Riga Nordic University (RNU) Bachelor Thesis (`42484 Information Systems`):
**"Development of a Web-Based Student Support Guide with Automated Monitoring of Official Sources"**
Author: Sarvar ANVAROV (Study Agreement `26-1220`).

---

## Key Features (Strict Scope Alignment with RNU Annex I)

- **Fergana University Coverage (3 Universities, 30 Verified Public Official Pages):**
  - **Riga Nordic University (RNU) - Fergana Branch** (primary focus, default university): 15 monitored pages across `rnu.uz` and parent policy pages on `rnu.lv`.
  - **Fergana State University (FerSU / FarDU):** 8 monitored pages across `fdu.uz` and `unilibrary.uz/universities/28`.
  - **Fergana State Technical University (FSTU / FDTU):** 7 monitored pages across `fstu.uz`, `lms.fstu.uz`, and `raqamli.fstu.uz` (reflecting the 2025 reorganization of FerPI and TUIT Fergana branch).
- **10 Common Student Situations:** Structured Uzbek-language step-by-step guidance prioritizing the selected university's verified official instructions (with direct source URLs and verification dates) and clearly separating general recommendations (`Umumiy tavsiya`).
- **Zero Generative AI at the Point of Use:** Deterministic knowledge base routing and Uzbek keyword filtering with no runtime LLM calls.
- **Automated Monitoring & Pre-Publication Review Gating:** Python monitoring script (`src/univer_guide/`) extracts normalized main content, filters volatile HTML noise (clocks, counters, CSRF tokens, footers), protects factual entities (dates, phone numbers, emails, fees), logs failed checks, retains last-known-good snapshots during source failures, and flags affected instructions as `review_required` prior to publication.
- **GitHub Pages + GitHub Actions Automation:** Static frontend (`web/`, styled as a 3-column rectangular information portal with an independent emerald-slate and amber palette) deployed to GitHub Pages alongside nightly scheduled monitoring (`monitor.yml`, `0 22 * * *` UTC = 03:00 Fergana time), automatic Pages refresh via `workflow_run`, and continuous integration tests (`ci.yml`).

---

## Repository Structure

```text
.
├── .github/workflows/          # ci.yml, monitor.yml, deploy-pages.yml
├── data/
│   ├── universities.json       # 3 Fergana universities with verified contacts
│   ├── situations.json         # 10 common student situations (Uzbek + English)
│   ├── sources.json            # 30 verified public official URLs + selectors
│   ├── instructions.json       # 22 official instructions + 10 general recommendations
│   ├── snapshots/              # Last-known-good normalized page snapshots
│   └── reports/                # latest_monitor_report.json, review_queue.json, history
├── src/univer_guide/
│   ├── schema.py               # KB loader and traceability validator
│   ├── router.py               # Deterministic university-prioritized guidance router
│   ├── extractor.py            # HTML main-content extractor & noise normalizer
│   ├── differ.py               # Raw-HTML baseline vs normalized + entity-guarded differ
│   ├── fetcher.py              # Polite HTTP client with categorized failure handling
│   ├── pipeline.py             # Monitoring cycle, review queue, and web bundle export
│   └── cli.py                  # CLI entrypoint (validate, build-web, monitor)
├── web/                        # Static Uzbek-language web interface for GitHub Pages
├── tests/                      # Automated unit and local HTTP integration tests
├── evaluation/                 # Controlled empirical benchmarks (scenarios, diffing, faults)
├── results/                    # Saved executed JSON/CSV outputs and matplotlib figures
└── notes/                      # Decisions, scope assumptions, experiment setup, validation
```

---

## Quick Start & Reproducibility

### 1. Environment Setup
Python 3.13 or 3.14 is recommended (Python 3.13 is pinned in GitHub Actions workflows for mature binary wheel availability of `lxml` on `ubuntu-latest`, rather than the newly released Python 3.15).

```bash
python -m pip install -r requirements.txt
```

### 2. Validate Knowledge Base & Build Static Web Bundle
```bash
PYTHONPATH=src python -m univer_guide.cli validate
PYTHONPATH=src python -m univer_guide.cli build-web --output web/data/published_guide.json
```

### 3. Run Automated Tests
```bash
PYTHONPATH=src pytest -v
# Or using standard library unittest:
PYTHONPATH=src python -m unittest discover -s tests -v
```

### 4. Run Controlled Evaluation Benchmarks & Regenerate Charts
```bash
python evaluation/run_all_evals.py
```
Outputs are written to `results/` (`scenario_eval.*`, `change_detection_eval.json`, `change_detection_sweep.csv`, `failure_eval.*`, `summary_metrics.json`, and two 300-DPI figures).

### 5. Run Live Official Source Monitoring
```bash
PYTHONPATH=src python -m univer_guide.cli monitor --timeout 20 --rebuild-web
```

### 6. Preview Uzbek Web Interface Locally
```bash
python -m http.server 8000 --directory web
```
Then open `http://127.0.0.1:8000/` in a browser.
