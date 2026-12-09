# LifeBridge AI — preliminary source and safety review

Date: 10 December 2026 (IST). Scope: supplied actions.json, sources.json and emergency_contacts.json. This is a preliminary technical/reference audit, not professional emergency or medical certification. Runtime records have not been modified.

## Structural checks

- JSON parsed: 29 actions, 11 sources, 1 emergency contact.
- Every action's referenced source ID exists. Two associations lack reciprocal action IDs in the source record: `act_fire_gas_ventilation` → `src_ndma_earthquake`; `act_infra_power_lines` → `src_ndma_sachet_flood`.
- Do not simply add reverse mappings: establish specific guidance and applicability first.
- Source review and expiry metadata are internal declarations, not proof of review.

## Reference review

| Scope | Finding | More specific reference / next step |
|---|---|---|
| Emergency contact | Nationwide unified 112 supported by MHA | [ERSS](https://www.mha.gov.in/emergency-response-support-system-erss) |
| Flood | General avoidance of floodwater and electrical hazards supported; homepage citations insufficient for exact instructions | [WHO flood safety](https://www.who.int/europe/emergencies/situations/climate-crisis-extreme-weather/public-health-advice-on-protecting-your-health-before-during-and-after-floods); [MHA flood guidance](https://www.dgfscdhg.gov.in/floods) (indexed excerpt; full page fetch failed) |
| Fire | General stairs/no lift and low-smoke guidance supported in government excerpt; exact instructions need verification | [MHA fire survival guide](https://www.dgfscdhg.gov.in/node/3962) (full page fetch failed) |
| Earthquake/entrapment | General NDMA homepage does not establish flood-door advice | [SACHET dos and don'ts](https://sachet.ndma.gov.in/DosDont); hazard-specific content was not fully accessible |
| Burns | WHO supports running-water cooling and avoiding harmful substances; precise duration and exceptions need careful interpretation | [WHO Burns](https://www.who.int/news-room/fact-sheets/detail/burns/) |
| Heat illness | WHO prioritizes emergency assistance and rapid cooling for suspected heatstroke | [WHO Heatwaves Q&A](https://www.who.int/news-room/questions-and-answers/item/heatwaves-how-to-stay-cool) |
| Road crash | WHO confirms urgency of post-crash care but not every detailed movement/scene instruction | [WHO Road traffic injuries](https://www.who.int/news-room/fact-sheets/detail/road-traffic-injuries); [Red Cross First Aid Steps](https://www.redcross.org/take-a-class/first-aid/performing-first-aid/first-aid-steps) (US emergency numbers must not be imported) |
| Medical | MoHFW homepage is not a specific first-aid reference; blanket wording on keeping patients still may omit lifesaving exceptions | [Red Cross First Aid Steps](https://www.redcross.org/take-a-class/first-aid/performing-first-aid/first-aid-steps); obtain India-specific professional review |
| Cyclone/landslide/infrastructure | Exact action-level support remains incomplete; live warnings are not fetched | [IMD cyclone guidance](https://rsmcnewdelhi.imd.gov.in/dos-and-dont-does.php); [SACHET](https://sachet.ndma.gov.in/DosDont) |

## Priority issues before real-world use

1. Never present LOW text-only urgency as overall safety when media analysis fails. Preserve follow-up context and provenance; repeated 503 errors occurred during reassessment.
2. Review electrical isolation instructions: never require approaching wet equipment or crossing floodwater. Defer to qualified responders when safety is uncertain. Review conflicting fire/flood/gas advice.
3. Review patient movement, breathing/CPR exceptions, burn and heatstroke actions with qualified professionals.
4. Require precise action-level source support, explicit applicability and independent expert review.
5. Add regression tests covering reciprocal mappings, media failure, follow-up context, negated hazards and multi-hazard conflicts.

## Limitations

This is partial corroboration and reference discovery, not a complete one-to-one validation of all 29 actions. Some official pages were accessible only as search excerpts. No knowledge-base changes, new review dates or expert certifications are asserted here. Use fictional reports for demonstrations and retain the 112/manual fallback. The deployed version remains a decision-support prototype.
