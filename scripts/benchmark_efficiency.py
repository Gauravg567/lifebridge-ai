"""Reproducible component microbenchmarks; no network, AI calls or private reports."""
from __future__ import annotations

import json
import re
from statistics import median
from timeit import repeat

from config import AppConfig
from schemas import ActionRecord, GeminiIncidentExtraction
from services.ai_resources import schema_for
from services.evidence import EvidenceMatcher
from services.knowledge_service import KnowledgeBase


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[‘’“”\x27\x22]", "", text.lower())).strip()


def _legacy_match(quote: str, report: str) -> bool:
    """Reference for the pre-optimization repeated normalization algorithm."""
    cleaned = _normalize(quote).strip(".,;:!? ")
    if len(cleaned) < 2:
        return False
    normalized = _normalize(report)
    if cleaned in normalized:
        return True
    stripped = re.sub(r"[^\w\s]", "", cleaned)
    return len(stripped) >= 3 and stripped in re.sub(r"[^\w\s]", "", normalized)


def _legacy_lookup(actions, categories):
    seen = set()
    result = []
    for category in categories:
        for action in actions:
            if action.active and action.country == "IN" and action.category == category and action.action_id not in seen:
                result.append(action)
                seen.add(action.action_id)
    return result


def _measure(label, before, after, iterations):
    assert before() == after(), f"Result mismatch: {label}"
    old = median(repeat(before, number=iterations, repeat=5)) / iterations * 1000
    new = median(repeat(after, number=iterations, repeat=5)) / iterations * 1000
    print(f"{label}: {old:.4f} ms -> {new:.4f} ms | {old/new:.1f}x | {(1-new/old)*100:.1f}% reduction")


def main():
    report = ("Water is rising inside the house; the door is jammed. Two people need help. " * 65)[:5000]
    quotes = ["water is rising", "door is jammed", "two people need help", "water, is rising", "no such phrase"] * 8

    def prepared_match():
        matcher = EvidenceMatcher(report)
        return [matcher.matches(quote) for quote in quotes]

    _measure("Evidence checks (40 quotes)", lambda: [_legacy_match(q, report) for q in quotes], prepared_match, 200)
    _measure("Gemini schema preparation", GeminiIncidentExtraction.model_json_schema,
             lambda: schema_for(GeminiIncidentExtraction), 100)
    payload = json.loads(AppConfig().actions_path.read_text(encoding="utf-8"))
    actions = tuple(ActionRecord.model_validate(x) for x in payload["actions"])
    kb = KnowledgeBase({}, (), {}, {}, actions, ())
    categories = ["flood", "fire", "public_safety_hazard"]
    _measure(f"Candidate lookup ({len(actions)} actions)", lambda: _legacy_lookup(actions, categories),
             lambda: kb.get_candidate_actions(categories), 10000)
    print("Medians of five batches; synthetic component timings only. Not a measurement of end-to-end Gemini latency.")


if __name__ == "__main__":
    main()
