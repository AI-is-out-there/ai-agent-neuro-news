"""Build main idea and short explanation from paper abstract (optional OpenAI)."""

from __future__ import annotations

import json
import re

import requests

from neuro_news.pubmed_client import Paper

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def summarize_paper(paper: Paper, *, openai_api_key: str | None, openai_model: str) -> tuple[str, str]:
    """Return (main_idea, short_explanation)."""
    if openai_api_key:
        try:
            return _summarize_with_openai(paper, openai_api_key, openai_model)
        except Exception:
            pass
    return _summarize_from_abstract(paper.abstract)


def _summarize_from_abstract(abstract: str) -> tuple[str, str]:
    if not abstract.strip():
        return (
            "No abstract available on PubMed.",
            "Read the full paper for details.",
        )

    text = re.sub(r"\s+", " ", abstract).strip()
    sections = _labeled_sections(abstract)

    main_idea = ""
    for key in (
        "CONCLUSIONS",
        "Conclusion",
        "Conclusions",
        "CONCLUSION",
        "BACKGROUND",
        "Background",
        "INTRODUCTION",
        "Introduction",
    ):
        if key in sections:
            main_idea = _first_sentence(sections[key])
            break
    if not main_idea:
        main_idea = _first_sentence(text)

    explanation_source = ""
    for key in ("RESULTS", "Results", "METHODS", "Methods", "UNASSIGNED"):
        if key in sections:
            explanation_source = sections[key]
            break
    if not explanation_source:
        explanation_source = text

    short_explanation = _truncate(_first_sentences(explanation_source, 3), 500)
    return main_idea, short_explanation


def _labeled_sections(abstract: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    for line in abstract.split("\n\n"):
        if ":" in line[:40]:
            label, _, body = line.partition(":")
            sections[label.strip()] = body.strip()
    return sections


def _first_sentence(text: str) -> str:
    sentences = _SENTENCE_SPLIT.split(text.strip())
    return sentences[0].strip() if sentences else text.strip()


def _first_sentences(text: str, count: int) -> str:
    sentences = _SENTENCE_SPLIT.split(text.strip())
    return " ".join(sentences[:count]).strip()


def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


def _summarize_with_openai(paper: Paper, api_key: str, model: str) -> tuple[str, str]:
    prompt = (
        "You summarize PubMed neuroscience papers for a Telegram channel.\n"
        "Given the title and abstract, respond with JSON only:\n"
        '{"main_idea": "1 sentence core finding", "short_explanation": "2-3 sentences plain language"}\n\n'
        f"Title: {paper.title}\n\nAbstract:\n{paper.abstract or '(none)'}"
    )
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
        },
        timeout=60,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    data = json.loads(content)
    return (
        str(data.get("main_idea", "")).strip() or _summarize_from_abstract(paper.abstract)[0],
        str(data.get("short_explanation", "")).strip()
        or _summarize_from_abstract(paper.abstract)[1],
    )
