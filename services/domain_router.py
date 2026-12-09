"""Config-driven incident domain routing and multi-hazard resolution."""

from __future__ import annotations

from dataclasses import dataclass

from services.knowledge_service import KnowledgeBase

# Normalized category aliases mapping natural Gemini labels to canonical domain IDs
_CATEGORY_ALIASES: dict[str, str] = {
    "flood": "flood",
    "floods": "flood",
    "flooding": "flood",
    "waterlogging": "flood",
    "flash_flood": "flood",
    "urban_flood": "flood",
    "drowning": "flood",
    "fire": "fire",
    "smoke": "fire",
    "gas_leak": "fire",
    "electrical_fire": "fire",
    "wildfire": "fire",
    "trapped": "trapped_structural",
    "trapped_structural": "trapped_structural",
    "building_collapse": "trapped_structural",
    "structural_collapse": "trapped_structural",
    "elevator_trapped": "trapped_structural",
    "entrapment": "trapped_structural",
    "medical": "medical_emergency",
    "medical_emergency": "medical_emergency",
    "injury": "medical_emergency",
    "burn": "medical_emergency",
    "burns": "medical_emergency",
    "heatwave": "medical_emergency",
    "heatstroke": "medical_emergency",
    "snakebite": "medical_emergency",
    "road_accident": "road_accident",
    "traffic_accident": "road_accident",
    "vehicle_crash": "road_accident",
    "car_crash": "road_accident",
    "disaster": "natural_disaster",
    "natural_disaster": "natural_disaster",
    "earthquake": "natural_disaster",
    "cyclone": "natural_disaster",
    "storm": "natural_disaster",
    "landslide": "natural_disaster",
    "lightning": "natural_disaster",
    "public_safety": "public_safety_hazard",
    "public_safety_hazard": "public_safety_hazard",
    "dangerous_infrastructure": "public_safety_hazard",
    "electrical_hazard": "public_safety_hazard",
    "downed_power_line": "public_safety_hazard",
    "violence": "public_safety_hazard",
    "assault": "public_safety_hazard",
}

_SUBCATEGORY_PROMOTIONS: dict[str, str] = {
    "flood": "flood",
    "flash_flood": "flood",
    "urban_flood": "flood",
    "fire": "fire",
    "gas_leak": "fire",
    "earthquake": "natural_disaster",
    "cyclone": "natural_disaster",
    "landslide": "natural_disaster",
    "lightning": "natural_disaster",
    "trapped": "trapped_structural",
    "collapse": "trapped_structural",
    "burn": "medical_emergency",
    "cardiac": "medical_emergency",
    "road_crash": "road_accident",
}


@dataclass(frozen=True)
class DomainRouteResult:
    """Normalized routing output across configured incident domains."""

    primary_category: str
    subcategory: str
    active_categories: tuple[str, ...]
    is_supported: bool
    routing_reason: str


def normalize_category_label(label: str, subcategory: str = "") -> str | None:
    """Map an arbitrary category or subcategory string to a configured canonical ID."""
    key = label.strip().lower().replace("-", "_").replace(" ", "_")
    if key in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[key]

    sub_key = subcategory.strip().lower().replace("-", "_").replace(" ", "_")
    if sub_key in _SUBCATEGORY_PROMOTIONS:
        return _SUBCATEGORY_PROMOTIONS[sub_key]

    return None


def route_incident(
    kb: KnowledgeBase,
    raw_category: str,
    raw_subcategory: str,
    additional_categories: list[str],
    safety_screen_categories: tuple[str, ...],
    out_of_vertical_scope: bool,
) -> DomainRouteResult:
    """Resolve canonical active categories using Gemini signals and safety screening."""
    clean_raw_cat = raw_category.strip().lower().replace("-", "_").replace(" ", "_")
    clean_sub = (raw_subcategory or "general").strip().lower().replace("-", "_").replace(" ", "_")

    if (
        (out_of_vertical_scope or clean_raw_cat in {"unsupported", "non_emergency", "out_of_scope"})
        and not safety_screen_categories
    ):
        resolved_cat = "non_emergency" if clean_raw_cat == "non_emergency" else "unsupported"
        return DomainRouteResult(
            primary_category=resolved_cat,
            subcategory=clean_sub or "general",
            active_categories=(),
            is_supported=False,
            routing_reason=(
                "Incident falls outside the Emergency and Disaster Response knowledge base "
                "or does not represent an active emergency."
            ),
        )

    ordered_cats: list[str] = []

    def _add_if_valid(candidate: str | None) -> None:
        if candidate and candidate in kb.categories_by_id and candidate not in ordered_cats:
            ordered_cats.append(candidate)

    _add_if_valid(normalize_category_label(clean_raw_cat, clean_sub))
    for extra in additional_categories:
        _add_if_valid(normalize_category_label(extra))
    for screened in safety_screen_categories:
        _add_if_valid(screened)

    if not ordered_cats:
        return DomainRouteResult(
            primary_category="unsupported",
            subcategory=clean_sub or "general",
            active_categories=(),
            is_supported=False,
            routing_reason="No matching incident category found in reviewed domain configuration.",
        )

    return DomainRouteResult(
        primary_category=ordered_cats[0],
        subcategory=clean_sub or "general",
        active_categories=tuple(ordered_cats),
        is_supported=True,
        routing_reason=f"Routed to reviewed category list: {', '.join(ordered_cats)}.",
    )
