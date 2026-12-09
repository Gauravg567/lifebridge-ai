"use strict";

// Pure incident presentation and request helpers; importable directly in Node tests.
(function (root) {
  function sameAttachments(a, b) {
    return a.length === b.length && a.every((file, index) => file === b[index]);
  }
  const reportedMediaContext = Object.freeze({
    flood: "I report that flooding is happening now.",
    fire: "I report that a fire or smoke emergency is happening now.",
    trapped_structural: "I report that someone is trapped in an emergency now.",
    medical_emergency: "I report that a medical emergency is happening now.",
    road_accident: "I report that a road crash emergency is happening now.",
    natural_disaster: "I report that a natural disaster emergency is happening now.",
    public_safety_hazard: "I report that a public safety hazard is present now."
  });
  function followupText(original, answer, category, confirmed) {
    if (original.trim()) return original.trim() + "\n\n" + answer.trim();
    if (confirmed && Object.hasOwn(reportedMediaContext, category)) {
      return reportedMediaContext[category] + "\n\n" + answer.trim();
    }
    return null;
  }
  function typedViewWithMedia(data, media) {
    // A typed-only LOW label is not an all-clear for unassessed or potentially hazardous media.
    const incomplete = !media || media.possible_category !== "unknown" ||
      (media.observations || []).some(item => item.relevance !== "unrelated");
    return {...data, media_context: true,
      urgency: incomplete && ["low", "unknown"].includes(data.urgency) ? "unknown" : data.urgency,
      urgency_advisory_note: (data.urgency_advisory_note || "") +
        " This rating and checklist use typed reports only. Attachment evidence is not independently confirmed." +
        (incomplete ? " Overall safety is not established." : "")};
  }

  function normalizeQuestion(value) {
    return String(value || "").toLowerCase().replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();
  }
  function compactQuestions(typedQuestions, mediaQuestions, data, rawReport = "") {
    const report = data || {};
    // Only quotes matched to the typed input are eligible, not AI image observations.
    const quotes = (report.reported_facts || []).filter(f => f.evidence_verified_in_input === true && typeof f.evidence === "string").map(f => normalizeQuestion(f.evidence));
    const explicitCount = /^(?:\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(?:people|persons?|adults?|children|kids?|men|women|individuals?)\s+(?:currently\s+)?need(?:s)?\s+(?:help|rescue|assistance)(?:\s|$)/;
    const ambiguous = /\b(?:not|no|nobody|none|maybe|possibly|approximately|about|around|unknown|unclear|if|might|could|perhaps|guess|or|only|at least|at most|actually|instead|correction|previously|earlier|yesterday)\b/;
    // Require a whole written sentence as well as a matching evidence quote. If the report
    // contains corrections, ambiguity or multiple different count statements, keep the question.
    const sentences = String(rawReport || "").split(/[.!?;\n]+/).map(normalizeQuestion).filter(Boolean);
    const countClaims = sentences.filter(q => explicitCount.test(q) && !ambiguous.test(q));
    const hasCount = report.ai_analyzed === true && !ambiguous.test(normalizeQuestion(rawReport)) && new Set(countClaims).size === 1 && quotes.some(q => explicitCount.test(q) && !ambiguous.test(q) && countClaims.some(claim => claim === q || claim.startsWith(q + " ")));
    const isFlood = report.category === "flood";
    const out = [], seen = new Set();
    function add(question, fromMedia) {
      if (typeof question !== "string" || !question.trim()) return;
      let label = question.trim(), key = normalizeQuestion(label);
      // These narrowly scoped patterns cover the actual static flood questions.
      // Do not drop other questions merely because similar keywords occur.
      if (isFlood && /^if already known is a dry (?:and )?safe route to (?:a )?higher (?:floor|ground) available$/.test(key)) {
        label = "If already known, is a dry, safe route to a higher floor or higher ground available?";
        key = "flood dry safe higher route";
      } else if (/^how many people need rescue or help moving(?: including anyone with limited mobility)?$/.test(key)) {
        if (hasCount) {
          label = "Does anyone need help moving to safety, including anyone with limited mobility?"; key = "mobility assistance";
        } else {label = "How many people need rescue or help moving, including anyone with limited mobility?"; key = "people count and mobility";}
      } else if (/^does anyone need help moving to safety$/.test(key)) {
        // Mobility is distinct from headcount. Preserve the question if not established.
        if (isFlood && hasCount) {label = "Does anyone need help moving to safety, including anyone with limited mobility?"; key = "mobility assistance";}
      } else if (/^does anyone currently need emergency assistance$/.test(key) && hasCount && report.temporality === "current" && report.immediate_danger === true) {
        return;
      } else if (fromMedia && /^is this happening now or is this older or illustrative material$/.test(key) && report.temporality === "current") {
        // The written report may be current even if its image is old. Never conflate them.
        label = "Do the attachments show this current incident, or are they older or illustrative?";
        key = "attachment timing and relationship";
      }
      if (!seen.has(key)) {seen.add(key);out.push(label);}
    }
    (typedQuestions || []).forEach(q => add(q, false));
    (mediaQuestions || []).forEach(q => add(q, true));
    return out;
  }
  function severityClass(value) {
    const s = String(value || "unknown").toLowerCase();
    return "risk-level-" + (["critical", "high", "medium", "low", "unknown"].includes(s) ? s : "unknown");
  }

  async function requestJson(fetcher, url, options, signal) {
    const response = await fetcher(url, {...options, signal});
    return {status: response.status, body: await response.json()};
  }

  const api = Object.freeze({sameAttachments, reportedMediaContext, followupText,
    typedViewWithMedia, normalizeQuestion, compactQuestions, severityClass, requestJson});
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.LifeBridgeLogic = api;
})(globalThis);
