from __future__ import annotations

import re
from collections import Counter
from typing import Any


CATEGORY_KEYWORDS = {
    "investor": [
        "investor",
        "vc",
        "venture",
        "capital",
        "angel",
        "fund",
        "partner",
        "principal",
        "associate",
    ],
    "pilot contact": [
        "innovation",
        "operations",
        "procurement",
        "product",
        "business development",
        "growth",
        "head of",
        "director",
        "vp",
        "chief",
        "ceo",
        "founder",
    ],
    "strategic partner": [
        "partnership",
        "alliances",
        "ecosystem",
        "platform",
        "channel",
        "corporate development",
    ],
    "multiplier": [
        "community",
        "newsletter",
        "podcast",
        "accelerator",
        "incubator",
        "mentor",
        "advisor",
        "speaker",
        "creator",
    ],
    "technical builder": [
        "engineer",
        "developer",
        "cto",
        "technical",
        "architect",
        "data scientist",
        "machine learning",
        "ai",
        "software",
    ],
    "academic": [
        "professor",
        "researcher",
        "phd",
        "university",
        "lab",
        "academic",
        "institute",
        "faculty",
    ],
}

HIGH_SIGNAL_TERMS = [
    "founder",
    "ceo",
    "cto",
    "partner",
    "director",
    "head",
    "vp",
    "lead",
    "principal",
    "innovation",
    "ai",
    "automation",
    "linkedin",
    "outreach",
    "sales",
    "b2b",
    "saas",
    "startup",
    "climate",
    "health",
    "fintech",
    "enterprise",
]

LOW_RELEVANCE_TERMS = [
    "student",
    "recruiter",
    "talent acquisition",
    "job seeker",
    "unemployed",
    "intern",
]


def text_for(contact: dict[str, Any]) -> str:
    return " ".join(str(contact.get(field, "") or "") for field in [
        "title",
        "company",
        "location",
        "source",
        "notes",
    ]).lower()


def contains_term(text: str, term: str) -> bool:
    escaped = re.escape(term.lower())
    return bool(re.search(rf"(^|\W){escaped}($|\W)", text))


def score_contact(contact: dict[str, Any]) -> tuple[int, str, list[str]]:
    text = text_for(contact)
    reasons: list[str] = []
    score = 20
    category_hits: Counter[str] = Counter()

    for category, terms in CATEGORY_KEYWORDS.items():
        matches = [term for term in terms if contains_term(text, term)]
        if matches:
            category_hits[category] += len(matches)
            score += min(30, 10 + (len(matches) * 5))
            reasons.append(f"{category}: {', '.join(matches[:3])}")

    high_signal_matches = [term for term in HIGH_SIGNAL_TERMS if contains_term(text, term)]
    if high_signal_matches:
        score += min(25, len(high_signal_matches) * 5)
        reasons.append(f"high-signal role/topic: {', '.join(high_signal_matches[:4])}")

    low_matches = [term for term in LOW_RELEVANCE_TERMS if contains_term(text, term)]
    if low_matches:
        score -= min(35, len(low_matches) * 15)
        reasons.append(f"lower relevance signal: {', '.join(low_matches[:3])}")

    if str(contact.get("linkedin_url", "") or "").strip():
        score += 5
    if str(contact.get("notes", "") or "").strip():
        score += 5
    if str(contact.get("company", "") or "").strip():
        score += 5

    score = max(0, min(100, score))
    category = "low relevance"
    if score >= 35 and category_hits:
        category = category_hits.most_common(1)[0][0]
    elif score >= 45:
        category = "pilot contact"

    if not reasons:
        reasons.append("limited matching signal")
    return score, category, reasons
