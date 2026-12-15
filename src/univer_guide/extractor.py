"""HTML content extraction, volatile-noise normalization, and factual-entity parsing."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Iterable

from bs4 import BeautifulSoup

DEFAULT_STRIP_SELECTORS = [
    "script",
    "style",
    "noscript",
    "svg",
    "iframe",
    "template",
    "nav",
    "header",
    "footer",
    ".cookie-notice",
    ".cookie-banner",
    ".news-ticker",
    ".visitor-counter",
    ".live-clock",
    ".breadcrumb",
    "[aria-hidden='true']",
]

# vaqt, counter va tokenlar har safar o'zgaradi, shularni olib tashlaymiz
NOISE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Dynamic timestamps / clocks (e.g., "Updated: 14:22:09", "2026-12-14 23:10:05")
    (re.compile(r"\b\d{1,2}:\d{2}(:\d{2})?\s*(AM|PM|UZT|UTC|EET)?\b", re.IGNORECASE), " "),
    (re.compile(r"(last\s+checked|page\s+generated|server\s+time|oxirgi\s+tashrif|soat)\s*:?[^\n]{0,40}", re.IGNORECASE), " "),
    # Visitor / view counters
    (re.compile(r"(views|visitors|online|ko['’`]?rishlar|tashrif\s+buyuruvchilar)\s*:?\s*[\d,\.\s]+", re.IGNORECASE), " "),
    # CSRF / session / nonce tokens
    (re.compile(r"(csrf|nonce|session[_-]?id|token)\s*[:=]\s*[A-Za-z0-9_\-\.]{8,}", re.IGNORECASE), " "),
    # Copyright year ranges in footers
    (re.compile(r"©\s*\d{4}(\s*[-–]\s*\d{4})?", re.IGNORECASE), " "),
]

# telefon, sana va summa kichkina o'zgarsa ham qolib ketmasin
PHONE_RE = re.compile(r"\+?\d{3}[\s\-]?\(?\d{2}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
DATE_RE = re.compile(
    r"\b(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2}|"
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|oktabr|noyabr|dekabr)\s+\d{1,2}(?:,?\s+\d{4})?)\b",
    re.IGNORECASE,
)
FEE_RE = re.compile(
    r"(?:(?:€|\$|EUR|USD|UZS|so['’`]?m)\s*\d[\d\s,.]*|\d[\d\s,.]*\s*(?:€|\$|EUR|USD|UZS|so['’`]?m))",
    re.IGNORECASE,
)


@dataclass
class ExtractedPage:
    """Normalized representation of a fetched HTML page."""

    raw_sha256: str
    normalized_text: str
    normalized_sha256: str
    word_count: int
    factual_entities: dict[str, list[str]]
    used_selector: str


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def extract_factual_entities(text: str) -> dict[str, list[str]]:
    """Extract normalized dates, phone numbers, email addresses, and tuition/fee amounts."""
    phones = sorted({re.sub(r"\s+", " ", m.group(0).strip()) for m in PHONE_RE.finditer(text)})
    emails = sorted({m.group(0).strip().lower() for m in EMAIL_RE.finditer(text)})
    dates = sorted({re.sub(r"\s+", " ", m.group(0).strip().lower()) for m in DATE_RE.finditer(text)})
    fees = sorted({re.sub(r"\s+", " ", m.group(0).strip().lower()) for m in FEE_RE.finditer(text)})
    return {
        "phones": phones,
        "emails": emails,
        "dates": dates,
        "fees": fees,
    }


def _select_main_node(soup: BeautifulSoup, css_selector: str) -> tuple[Any, str]:
    """Select the first matching non-empty content node from a comma-separated CSS selector list."""
    selectors = [sel.strip() for sel in css_selector.split(",") if sel.strip()]
    for sel in selectors:
        nodes = soup.select(sel)
        if nodes:
            # Pick the node with the richest visible text among matching candidates
            best = max(nodes, key=lambda n: len(n.get_text(" ", strip=True)))
            if best.get_text(" ", strip=True):
                return best, sel
    # ba'zi sahifalarda main yo'q, shunga body ga tushadi
    return (soup.body or soup), "fallback_body"


def extract_and_normalize(
    html: str,
    css_selector: str = "main, article, .entry-content, .content, body",
    strip_selectors: Iterable[str] | None = None,
) -> ExtractedPage:
    """Extract main textual content from HTML, remove volatile noise, and parse factual entities."""
    raw_hash = sha256_text(html)
    soup = BeautifulSoup(html, "lxml")

    combined_strips = list(DEFAULT_STRIP_SELECTORS)
    if strip_selectors:
        for sel in strip_selectors:
            if sel not in combined_strips:
                combined_strips.append(sel)

    for sel in combined_strips:
        for tag in soup.select(sel):
            tag.decompose()

    main_node, used_selector = _select_main_node(soup, css_selector)
    raw_lines = [line.strip() for line in main_node.get_text("\n", strip=True).splitlines()]
    raw_text = "\n".join(line for line in raw_lines if line)

    cleaned = raw_text
    for pattern, repl in NOISE_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)

    # Normalize line-level whitespace and drop empty lines
    norm_lines: list[str] = []
    for line in cleaned.splitlines():
        compact = re.sub(r"\s+", " ", line).strip()
        if compact:
            norm_lines.append(compact)

    normalized_text = "\n".join(norm_lines)
    entities = extract_factual_entities(normalized_text)
    words = normalized_text.split()

    return ExtractedPage(
        raw_sha256=raw_hash,
        normalized_text=normalized_text,
        normalized_sha256=sha256_text(normalized_text),
        word_count=len(words),
        factual_entities=entities,
        used_selector=used_selector,
    )
