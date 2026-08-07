from __future__ import annotations

from typing import Any


def full_name(contact: dict[str, Any]) -> str:
    name = f"{contact.get('first_name', '')} {contact.get('last_name', '')}".strip()
    return name or "there"


def first_name(contact: dict[str, Any]) -> str:
    return str(contact.get("first_name", "") or "").strip() or "there"


def role_line(contact: dict[str, Any]) -> str:
    title = str(contact.get("title", "") or "").strip()
    company = str(contact.get("company", "") or "").strip()
    if title and company:
        return f"your work as {title} at {company}"
    if title:
        return f"your work as {title}"
    if company:
        return f"your work at {company}"
    return "your work"


def category_context(category: str) -> str:
    return {
        "investor": "I am speaking with thoughtful investors around early market validation and the path from strong pilot signal to fundable traction.",
        "pilot contact": "I am looking for a small number of sharp pilot conversations with people close to the problem.",
        "strategic partner": "I am exploring a few partnership angles where there may be a useful overlap.",
        "multiplier": "I am mapping people who can help good ideas reach the right operators, founders, and communities.",
        "technical builder": "I am comparing notes with technical builders who understand what it takes to turn an idea into something reliable.",
        "academic": "I am looking for research-informed perspectives before overbuilding the product.",
        "low relevance": "I am doing careful discovery and thought your perspective may still be useful.",
    }.get(category, "I am doing careful discovery and thought your perspective may be useful.")


def generate_messages(contact: dict[str, Any]) -> tuple[str, str, str]:
    first = first_name(contact)
    category = str(contact.get("category", "") or "low relevance")
    role = role_line(contact)
    context = category_context(category)

    connection = (
        f"Hi {first}, I came across {role} and thought there may be a useful overlap. "
        "I am doing focused discovery and would be glad to connect."
    )

    long_message = (
        f"Hi {first}, thanks for connecting. I noticed {role}, which seemed relevant to a project I am building.\n\n"
        f"{context}\n\n"
        "The short version: I am building a manual-first outreach workflow that helps identify relevant contacts, "
        "prepare thoughtful messages, and track next steps without automating LinkedIn activity.\n\n"
        "If this is close to your world, I would be grateful for a brief perspective or a pointer to the right person."
    )

    follow_up = (
        f"Hi {first}, quick follow-up in case this got buried. "
        "I am still looking for a few practical perspectives and would appreciate any quick reaction, "
        "even if the answer is that someone else would be a better fit."
    )

    return connection, long_message, follow_up
