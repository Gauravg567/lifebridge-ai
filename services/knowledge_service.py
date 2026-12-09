"""Curated knowledge base and domain configuration loader.

Loads static JSON configuration and reviewed guidance records once at startup
and validates every record against strict Pydantic schemas.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from pathlib import Path

from config import AppConfig
from schemas import ActionRecord, EmergencyContactRecord, SourceRecord


@dataclass(frozen=True)
class KnowledgeBase:
    """Immutable in-memory store of reviewed emergency guidance and contacts."""

    vertical: dict[str, object]
    categories: tuple[dict[str, object], ...]
    categories_by_id: dict[str, dict[str, object]]
    sources_by_id: dict[str, SourceRecord]
    actions: tuple[ActionRecord, ...]
    contacts: tuple[EmergencyContactRecord, ...]

    _actions_by_category: dict[str, tuple[ActionRecord, ...]] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """Index the startup catalog; category membership is fixed until reload."""
        buckets: dict[str, list[ActionRecord]] = {}
        for action in self.actions:
            buckets.setdefault(action.category, []).append(action)
        object.__setattr__(self, "_actions_by_category", {
            category: tuple(actions) for category, actions in buckets.items()
        })

    def get_category(self, category_id: str) -> dict[str, object] | None:
        """Return category metadata by canonical ID if configured."""
        return self.categories_by_id.get(category_id)

    def get_source(self, source_id: str) -> SourceRecord | None:
        """Return a curated source record by ID."""
        return self.sources_by_id.get(source_id)

    def get_emergency_contacts(self, country: str = "IN") -> list[EmergencyContactRecord]:
        """Return active, reviewed emergency contacts for the target country."""
        target = country.upper()
        return [
            contact
            for contact in self.contacts
            if contact.active and contact.country == target
        ]

    def get_candidate_actions(self, categories: list[str], country: str = "IN") -> list[ActionRecord]:
        """Return active candidate actions matching any of the given categories."""
        target = country.upper()
        seen: set[str] = set()
        candidates: list[ActionRecord] = []
        for cat in categories:
            for action in self._actions_by_category.get(cat, ()):
                if (
                    action.active
                    and action.country == target
                    and action.action_id not in seen
                ):
                    seen.add(action.action_id)
                    candidates.append(action)
        return candidates

    def build_fallback_preview(self, country: str = "IN") -> dict[str, list[dict[str, object]]]:
        """Build pre-reviewed baseline actions per category for offline fallback resilience."""
        preview: dict[str, list[dict[str, object]]] = {}
        today = dt.date.today()
        target = country.upper()
        for cat in self.categories:
            cat_id = str(cat["category_id"])
            cat_actions: list[dict[str, object]] = []
            for action in self._actions_by_category.get(cat_id, ()):
                if (
                    action.active
                    and action.country == target
                    and not action.required_confirmed_context
                    and not action.requires_regional_confirmation
                ):
                    refs = []
                    all_sources_valid = True
                    for sid in action.supporting_source_ids:
                        src = self.sources_by_id.get(sid)
                        if (
                            not src
                            or not src.active
                            or src.review_status != "reviewed"
                            or src.country != target
                            or action.action_id not in src.supported_action_ids
                        ):
                            all_sources_valid = False
                            break
                        try:
                            if dt.date.fromisoformat(src.review_expires_at) < today:
                                all_sources_valid = False
                                break
                        except ValueError:
                            all_sources_valid = False
                            break
                        refs.append(
                            {
                                "source_id": src.source_id,
                                "organization": src.organization_name,
                                "title": src.title,
                                "url": src.url,
                                "review_date": src.review_date,
                            }
                        )
                    if all_sources_valid:
                        cat_actions.append(
                            {
                                "action_id": action.action_id,
                                "title": action.title,
                                "instructions": action.instructions,
                                "priority": action.priority,
                                "supporting_source_ids": list(action.supporting_source_ids),
                                "source_references": refs,
                                "verification_status": "Source-supported",
                            }
                        )
            preview[cat_id] = cat_actions
        return preview


def _load_json_file(path: Path) -> dict[str, object]:
    """Read and parse a UTF-8 JSON object from disk."""
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path.name}")
    return data


def load_knowledge_base(config: AppConfig) -> KnowledgeBase:
    """Load and validate domain configuration, sources, actions, and emergency contacts."""
    cat_payload = _load_json_file(config.categories_path)
    src_payload = _load_json_file(config.sources_path)
    act_payload = _load_json_file(config.actions_path)
    cnt_payload = _load_json_file(config.contacts_path)

    vertical = dict(cat_payload.get("vertical", {}))
    raw_categories = list(cat_payload.get("categories", []))
    categories_by_id = {str(item["category_id"]): item for item in raw_categories}

    sources_by_id: dict[str, SourceRecord] = {}
    for raw_src in src_payload.get("sources", []):
        source = SourceRecord.model_validate(raw_src)
        sources_by_id[source.source_id] = source

    actions = tuple(ActionRecord.model_validate(raw_act) for raw_act in act_payload.get("actions", []))
    contacts = tuple(
        EmergencyContactRecord.model_validate(raw_cnt)
        for raw_cnt in cnt_payload.get("contacts", [])
    )

    return KnowledgeBase(
        vertical=vertical,
        categories=tuple(raw_categories),
        categories_by_id=categories_by_id,
        sources_by_id=sources_by_id,
        actions=actions,
        contacts=contacts,
    )
