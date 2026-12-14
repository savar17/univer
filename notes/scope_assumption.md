# Scope Boundary & Assumptions

Aligned with the approved RNU Bachelor Thesis Annex I application.

## In-Scope
1. 10 common student situations and 26 verified public official web pages from 3 universities in Fergana, Uzbekistan (RNU Fergana Branch primary, FerSU, FSTU).
2. Structured JSON knowledge base containing official instructions, university identifiers, source references, verification dates, review flags, and clearly labelled general recommendations.
3. Python source-monitoring pipeline performing polite HTTP fetching, targeted HTML extraction, volatile-noise normalization, relevant change detection, failed-check logging, last-known-good retention, and `review_required` flagging prior to publication.
4. Responsive static Uzbek-language web interface prioritizing the selected university and visually distinguishing official instructions from general recommendations.
5. GitHub Pages deployment and scheduled GitHub Actions monitoring workflows.
6. Reproducible evaluation using 36 predefined student scenarios, 60 controlled HTML page pairs (with threshold sensitivity sweep and Baseline A comparison), and 24 controlled HTTP fault-injection trials.

## Explicit Out-of-Scope Exclusions
1. Generative AI chatbots or automatic LLM rewriting of student guidance.
2. Scraping behind authenticated portals (HEMIS student accounts, Moodle/LMS logins).
3. Optical character recognition (OCR) on scanned image PDFs or CAPTCHA bypassing.
4. Backend database server, admin CMS login, or user-submitted wiki editing.
5. Large-scale live student usability surveys (documented in Chapter 4 as Future Work).

## Key Assumptions
- Public university pages remain accessible via standard HTTP GET requests without bypassing anti-bot gates.
- Human review of `review_queue.json` occurs asynchronously before updating `data/instructions.json` and refreshing verified snapshots.
- Where a university does not publish an official public page for a situation (for example, RNU Fergana on-campus dormitory), showing a clearly labelled general recommendation (`Umumiy tavsiya`) is safer and more accurate than fabricating institutional rules.
