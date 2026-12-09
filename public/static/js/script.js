"use strict";

(function () {
  function readBootstrapData() {
    const el = document.getElementById("lifebridge-bootstrap");
    if (!el || !el.textContent) {
      return null;
    }
    try {
      return JSON.parse(el.textContent);
    } catch (_err) {
      return null;
    }
  }

  const bootstrap = readBootstrapData();
  const maxTextLength = (bootstrap && bootstrap.max_text_length) || 5000;
  let requestGeneration = 0;

  const analyzeForm = document.getElementById("analyze-form");
  const situationInput = document.getElementById("situation-input");
  const locationInput = document.getElementById("location-input");
  const languageSelect = document.getElementById("language-select");
  const charCountEl = document.getElementById("char-count");
  const formErrorEl = document.getElementById("form-error");
  const analyzeBtn = document.getElementById("analyze-btn");
  const clearBtn = document.getElementById("clear-btn");

  const copy112Btn = document.getElementById("copy-112-btn");
  const copyStatusEl = document.getElementById("copy-status");
  const networkBanner = document.getElementById("network-banner");

  const fallbackCategorySelect = document.getElementById("fallback-category-select");
  const fallbackConditionsList = document.getElementById("fallback-conditions-list");
  const fallbackLocationInput = document.getElementById("fallback-location-input");
  const fallbackSubmitBtn = document.getElementById("fallback-submit-btn");

  const loadingPanel = document.getElementById("loading-panel");
  const degradedPanel = document.getElementById("degraded-panel");
  const degradedMessageEl = document.getElementById("degraded-message");
  const degradedScreeningEl = document.getElementById("degraded-screening");

  const resultsSection = document.getElementById("results-section");
  const analysisModeNote = document.getElementById("analysis-mode-note");
  const urgencyBadge = document.getElementById("urgency-badge");
  const verificationBadge = document.getElementById("verification-badge");
  const contradictionAlert = document.getElementById("contradiction-alert");
  const contradictionList = document.getElementById("contradiction-list");
  const summaryText = document.getElementById("summary-text");
  const metaDl = document.getElementById("meta-dl");
  const urgencyAdvisory = document.getElementById("urgency-advisory");
  const dangerList = document.getElementById("danger-list");
  const factsList = document.getElementById("facts-list");
  const actionChecklist = document.getElementById("action-checklist");
  const checklistProgress = document.getElementById("checklist-progress");
  const noActionsNote = document.getElementById("no-actions-note");
  const clarificationList = document.getElementById("clarification-list");
  const missingList = document.getElementById("missing-list");
  const sourcesList = document.getElementById("sources-list");
  const assessmentNotices = document.getElementById("assessment-notices");

  function clearChildren(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function isSafeHttpsUrl(url) {
    return typeof url === "string" && /^https:\/\/[^\s"'<>]+$/i.test(url);
  }

  function appendSimpleListItems(listEl, items, emptyText) {
    clearChildren(listEl);
    if (!items || items.length === 0) {
      const li = document.createElement("li");
      li.textContent = emptyText;
      listEl.appendChild(li);
      return;
    }
    items.forEach(function (text) {
      const li = document.createElement("li");
      li.textContent = String(text);
      listEl.appendChild(li);
    });
  }

  function updateCharCount() {
    if (!situationInput || !charCountEl) {
      return;
    }
    const len = situationInput.value.length;
    charCountEl.textContent = len + " / " + maxTextLength + " characters";
  }

  function showFormError(msg) {
    if (!formErrorEl) {
      return;
    }
    if (!msg) {
      formErrorEl.hidden = true;
      formErrorEl.textContent = "";
      return;
    }
    formErrorEl.textContent = msg;
    formErrorEl.hidden = false;
  }

  function setOnlineStatusBanner() {
    if (!networkBanner) {
      return;
    }
    networkBanner.hidden = navigator.onLine !== false;
    if (!networkBanner.hidden) document.getElementById("manual-guidance").open = true;
  }

  window.addEventListener("online", setOnlineStatusBanner);
  window.addEventListener("offline", setOnlineStatusBanner);
  setOnlineStatusBanner();

  if (copy112Btn) {
    copy112Btn.addEventListener("click", function () {
      const phone = copy112Btn.getAttribute("data-phone") || "112";
      if (!/^[0-9]{3,11}$/.test(phone)) {
        return;
      }
      const confirmCopy = function (copied) {
        copy112Btn.textContent = copied ? "Copied: " + phone : "Dial: " + phone;
        if (copyStatusEl) {
          copyStatusEl.textContent = copied
            ? "Emergency helpline number " + phone + " copied to clipboard."
            : "Emergency helpline number is " + phone + ".";
        }
        window.setTimeout(function () {
          copy112Btn.textContent = "Copy Number (" + phone + ")";
        }, 2500);
      };

      if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
        navigator.clipboard
          .writeText(phone)
          .then(function () {
            confirmCopy(true);
          })
          .catch(function () {
            confirmCopy(false);
          });
      } else {
        confirmCopy(false);
      }
    });
  }

  document.querySelectorAll(".sample-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const sample = btn.getAttribute("data-sample") || "";
      if (situationInput) {
        situationInput.value = sample;
        updateCharCount();
        showFormError("");
        situationInput.focus();
      }
    });
  });

  if (situationInput) {
    situationInput.addEventListener("input", function () {
      updateCharCount();
      if (!formErrorEl.hidden && situationInput.value.trim()) {
        showFormError("");
      }
    });
    updateCharCount();
  }

  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      requestGeneration += 1;
      loadingPanel.hidden = true;
      analyzeBtn.disabled = false;
      fallbackSubmitBtn.disabled = false;
      if (situationInput) {
        situationInput.value = "";
        updateCharCount();
      }
      if (locationInput) {
        locationInput.value = "";
      }
      if (languageSelect) {
        languageSelect.value = "auto";
      }
      showFormError("");
      degradedPanel.hidden = true;
      resultsSection.hidden = true;
      if (situationInput) {
        situationInput.focus();
      }
    });
  }


  // One composer, no separate extraction or draft confirmation controls.
  const consent = document.getElementById("media-consent");
  const picker = document.getElementById("attachment-picker");
  const attachButton = document.getElementById("attach-button");
  const attachmentList = document.getElementById("attachment-list");
  const attachmentTotal = document.getElementById("attachment-total");
  const attachmentStatus = document.getElementById("attachment-status");
  const mediaResults = document.getElementById("media-results");
  const mediaResultError = document.getElementById("media-result-error");
  let attachments = [];
  let mediaBusy = false;
  let mediaController = null;
  const previewUrls = new Map();
  // Page-memory only. Never send cached AI observations to the text verifier.
  let lastMedia = null;
  let lastTypedSummary = "";
  let pendingFollowup = null;

  // BEGIN reliability helpers (pure, covered by Node regression tests)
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
  // END reliability helpers

  const attachmentTypes = {jpg:"image",jpeg:"image",png:"image",webp:"image",wav:"audio",mp3:"audio",mpeg:"audio",mpga:"audio",ogg:"audio",opus:"audio"};
  const attachmentHelp = "Up to 3 files · 4 MB total · Photos 3 MB / audio 1.5 MB each.";
  function invalidateResults() {
    lastMedia = null; lastTypedSummary = ""; pendingFollowup = null;
    requestGeneration += 1;
    if (mediaController) mediaController.abort();
    mediaController = null; mediaBusy = false;
    loadingPanel.hidden = true; analyzeBtn.disabled = false; fallbackSubmitBtn.disabled = false;
    mediaResults.hidden = true; resultsSection.hidden = true;
    degradedPanel.hidden = true;
  }
  function refreshAttachments() {
    attachmentList.querySelectorAll("audio").forEach(audio => audio.pause());
    for (const [file, url] of previewUrls) {
      if (!attachments.includes(file)) { URL.revokeObjectURL(url); previewUrls.delete(file); }
    }
    clearChildren(attachmentList);
    const bytes = attachments.reduce((sum, f) => sum + f.size, 0);
    consent.closest(".media-consent").hidden = attachments.length === 0;
    document.getElementById("media-privacy-note").hidden = attachments.length === 0;
    attachmentTotal.textContent = attachments.length + " / 3 files · " + Math.ceil(bytes / 1000) + " KB";
    attachButton.disabled = mediaBusy || attachments.length >= 3;
    picker.disabled = mediaBusy;
    attachments.forEach(function (file, index) {
      const chip = document.createElement("div"); chip.className = "attachment-chip";
      const detail = document.createElement("div"); detail.className = "attachment-label";
      const title = document.createElement("strong"); title.textContent = file.name;
      const meta = document.createElement("span"); meta.textContent = (attachmentTypes[file.name.split(".").pop().toLowerCase()] === "image" ? "Photo" : "Audio") + " · " + Math.ceil(file.size / 1000) + " KB";
      detail.append(title, meta);
      const remove = document.createElement("button"); remove.type = "button"; remove.className = "secondary-btn attachment-remove";
      remove.textContent = "×"; remove.setAttribute("aria-label", "Remove " + file.name); remove.disabled = mediaBusy;
      remove.addEventListener("click", function () {
        attachments.splice(index, 1); attachmentStatus.textContent = attachmentHelp; invalidateResults(); refreshAttachments(); attachButton.focus();
      });
      const kind = attachmentTypes[file.name.split(".").pop().toLowerCase()];
      if (!previewUrls.has(file)) previewUrls.set(file, URL.createObjectURL(file));
      if (kind === "image") {
        const img = document.createElement("img"); img.className = "attachment-preview";
        img.alt = "Selected image preview"; img.src = previewUrls.get(file); chip.appendChild(img);
      } else {
        const audio = document.createElement("audio"); audio.controls = true; audio.preload = "none";
        audio.src = previewUrls.get(file); audio.className = "attachment-audio";
        audio.setAttribute("aria-label", "Preview " + file.name); detail.appendChild(audio);
      }
      chip.append(detail, remove); attachmentList.appendChild(chip);
    });
  }
  attachButton.addEventListener("click", function () { picker.click(); });
  picker.addEventListener("change", function () {
    let errors = [];
    for (const file of Array.from(picker.files || [])) {
      const kind = attachmentTypes[file.name.split(".").pop().toLowerCase()];
      if (!kind || !file.size || file.size > (kind === "image" ? 3000000 : 1500000)) { errors.push("Unsupported or oversized: " + file.name); continue; }
      if (attachments.some(f => f.name === file.name && f.size === file.size && f.lastModified === file.lastModified)) continue;
      if (attachments.length >= 3 || attachments.reduce((n, f) => n + f.size, 0) + file.size > 4000000) { errors.push("Attachment limit reached: " + file.name); continue; }
      attachments.push(file);
    }
    picker.value = ""; invalidateResults();
    attachmentStatus.textContent = errors.length ? errors.join(" · ") : "Files ready. Uploaded only when you analyze.";
    refreshAttachments();
  });
  function cancelMedia() {
    if (mediaController) mediaController.abort();
    mediaController = null; mediaBusy = false; mediaResults.hidden = true; refreshAttachments();
  }
  clearBtn.addEventListener("click", function () {
    cancelMedia(); invalidateResults(); attachments = []; picker.value = ""; consent.checked = false;
    attachmentStatus.textContent = attachmentHelp; refreshAttachments();
  });
  fallbackSubmitBtn.addEventListener("click", function () { cancelMedia(); invalidateResults(); });
  refreshAttachments();
  [situationInput, locationInput, languageSelect].forEach(control => control.addEventListener("input", function () {
    const wasBusy = mediaBusy; invalidateResults(); if (wasBusy) refreshAttachments();
  }));
  consent.addEventListener("change", function () { if (!consent.checked) { invalidateResults(); refreshAttachments(); } });
  document.querySelectorAll(".sample-btn").forEach(button => button.addEventListener("click", function () { invalidateResults(); refreshAttachments(); }));


  // BEGIN final question helpers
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
  // END final question helpers

  function renderFollowup(target, questions, withMedia, mediaCategory, allowUpdate = false) {
    clearChildren(target); target.hidden = !questions.length && !allowUpdate;
    if (target.hidden) return;
    target.appendChild(intelText("strong", "Refine this assessment"));
    const hint = intelText("p", "Add known details only. Never investigate danger or delay help.", "help-text");
    target.appendChild(hint);
    if (target.id === "media-followup") {
      const list = document.createElement("ul");
      appendSimpleListItems(list, questions, "No questions available."); target.appendChild(list);
    }
    const answer = document.createElement("textarea"); answer.rows = 3; answer.maxLength = 1000;
    answer.placeholder = "Example: Two people need help moving. The stairs are dry.";
    answer.setAttribute("aria-label", "Additional incident details you already know");
    const needsContext = withMedia && !situationInput.value.trim();
    let confirmation = null;
    if (needsContext && Object.hasOwn(reportedMediaContext, mediaCategory)) {
      const label = document.createElement("label"); label.className = "media-consent";
      confirmation = document.createElement("input"); confirmation.type = "checkbox";
      label.append(confirmation, document.createTextNode(" " + reportedMediaContext[mediaCategory] + " (Check only if you know this is true.)"));
      target.appendChild(label);
    }
    const status = intelText("p", withMedia ? "Unchanged files reuse earlier, unconfirmed observations." : "Updates the written report.", "help-text");
    const submit = intelText("button", "Update assessment", "secondary-action-btn"); submit.type = "button";
    submit.addEventListener("click", function () {
      if (analyzeBtn.disabled) { status.textContent = "Analysis already in progress."; return; }
      const value = answer.value.trim();
      if (!value) { status.textContent = "Enter a known detail first."; return; }
      const combined = followupText(situationInput.value, value, mediaCategory, Boolean(confirmation && confirmation.checked));
      if (!combined) { status.textContent = "Confirm the current incident only if you know it is true, or enter a complete report (including timing) in the main input and select Analyze Situation."; return; }
      if (combined.length > maxTextLength) { status.textContent = "Report is too long. Edit it before updating."; return; }
      if (attachments.length && !consent.checked) { status.textContent = "Media permission is required to resubmit attachments."; return; }
      pendingFollowup = {media: lastMedia, previousSummary: lastTypedSummary};
      situationInput.value = combined; updateCharCount(); analyzeForm.requestSubmit();
    });
    target.append(answer, submit, status);
  }
  function graphButton(container, label, subtitle, handler) {
    const button = document.createElement("button"); button.type = "button"; button.className = "media-graph-node";
    button.append(intelText("strong", label), intelText("span", subtitle));
    button.addEventListener("click", handler); container.appendChild(button);
  }
  function renderMediaGraph(data, files, precautions) {
    const inputs = document.getElementById("media-graph-inputs");
    const actions = document.getElementById("media-graph-actions");
    const center = document.getElementById("media-graph-category");
    const detail = document.getElementById("media-graph-detail");
    [inputs, actions, center, detail].forEach(clearChildren);
    center.append(intelText("span", "Possible hazard"), intelText("strong", String(data.possible_category || "unknown").replaceAll("_", " ")), intelText("span", "Unconfirmed • urgency not established"));
    detail.textContent = "Select a node to inspect its evidence or source.";
    (data.observations || []).filter(item => item.relevance === "relevant" && item.observation).forEach(item => {
      graphButton(inputs, "Attachment " + item.attachment, "AI observation · " + item.relevance, function () {
        clearChildren(detail); detail.append(intelText("strong", (files[item.attachment-1] || {}).name || "Attachment"), intelText("p", item.observation || "No relevant observation."), intelText("p", "AI interpretation only; authenticity and incident identity not verified."));
      });
    });
    precautions.forEach(item => {
      graphButton(actions, item.title, "Conditional · source linked", function () {
        clearChildren(detail); detail.append(intelText("strong", item.condition), intelText("p", item.instructions));
        (item.sources || []).forEach(source => {
          if (!isSafeHttpsUrl(source.url)) return;
          const link = intelText("a", source.title); link.href = source.url; link.target = "_blank"; link.rel = "noopener noreferrer"; detail.appendChild(link);
        });
      });
    });
    if (!inputs.children.length) inputs.appendChild(intelText("p", "No usable observations."));
    document.getElementById("media-graph-action-column").hidden = !actions.children.length;
    document.getElementById("media-graph-grid").classList.toggle("without-precautions", !actions.children.length);
  }
  function renderMediaResults(data, files, typedResult) {
    mediaResults.hidden = false;
    const anchor = document.getElementById("media-anchor");
    // Put media inside the same results dashboard only when the typed plan succeeded.
    if (typedResult) document.getElementById("questions-card").insertAdjacentElement("afterend", mediaResults);
    else anchor.insertAdjacentElement("afterend", mediaResults);
    mediaResultError.textContent = "";
    const category = document.getElementById("media-result-category");
    const observationList = document.getElementById("media-result-observations");
    const comparison = document.getElementById("media-result-comparison");
    const uncertainty = document.getElementById("media-result-uncertainty");
    const guidance = document.getElementById("media-result-guidance");
    clearChildren(observationList); clearChildren(guidance); clearChildren(uncertainty);
    category.textContent = "Possible category (unconfirmed): " + String(data.possible_category || "unknown").replaceAll("_", " ");
    (data.observations || []).forEach(function (item) {
      const card = document.createElement("article"); card.className = "attachment-observation";
      const title = document.createElement("strong"); title.textContent = "Attachment " + item.attachment + " · " + (files[item.attachment - 1] || {}).name;
      const meta = document.createElement("p"); meta.className = "help-text"; meta.textContent = "AI observation · " + item.relevance;
      const detail = document.createElement("p"); detail.textContent = item.observation || "No emergency-related observation returned. This does not establish safety.";
      card.append(title, meta, detail); observationList.appendChild(card);
    });
    comparison.textContent = data.reused_observations ? "Prior attachment observations reused for unchanged files. Comparison with the updated typed report was not rerun." : data.relationship_to_text ? "Comparison with typed report (AI interpretation): " + data.relationship_to_text : "";
    document.getElementById("media-cross-comparison").textContent = data.relationship_between_attachments ? "Across attachments (AI interpretation): " + data.relationship_between_attachments : "";
    const unknowns = Array.from(new Set([...(data.uncertainty || []), "Authenticity, timing, location and actual conditions are not independently confirmed."]));
    appendSimpleListItems(uncertainty, unknowns, "No additional details available.");
    // If text has already been analyzed, do not introduce parallel, potentially conflicting actions.
    const precautions = typedResult ? [] : (data.conditional_guidance || []);
    const guidancePanel = document.getElementById("media-precautions-panel");
    const guidanceStatus = document.getElementById("media-guidance-status");
    guidancePanel.hidden = !precautions.length;
    guidanceStatus.hidden = precautions.length > 0 || Boolean(typedResult);
    guidanceStatus.textContent = data.typed_failed ? "Written assessment incomplete. Media actions withheld; use manual guidance." : "No separate media precautions available. If in immediate danger, call 112; use manual guidance.";
    document.getElementById("media-guidance-note").textContent = "Follow only if the stated conditions apply. Never delay emergency assistance.";
    document.getElementById("media-evidence-details").open = !typedResult && !precautions.length && Boolean((data.observations || []).length);
    renderMediaGraph(data, files, precautions);
    precautions.forEach(function (item) {
      const card = document.createElement("article"); card.className = "attachment-observation";
      const title = document.createElement("strong"); title.textContent = item.condition + " " + item.title;
      const desc = document.createElement("p"); desc.textContent = item.instructions;
      card.classList.add("precaution-card");
      title.className = "precaution-title";
      card.append(title, desc);
      (item.sources || []).forEach(function (source) {
        if (!isSafeHttpsUrl(source.url)) return;
        const link = document.createElement("a"); link.href = source.url; link.target = "_blank"; link.rel = "noopener noreferrer"; link.textContent = source.title; card.appendChild(link);
      });
      guidance.appendChild(card);
    });

    renderFollowup(document.getElementById("media-followup"), typedResult ? [] : compactQuestions([], data.questions, {}), true, data.possible_category);
  }

  async function analyzeWithAttachments(rawText, followup) {
    if (!consent.checked) { showFormError("Confirm permission to send attachments to Gemini."); consent.focus(); return; }
    if (rawText.length > maxTextLength) { showFormError("Report is too long."); return; }
    const generation = ++requestGeneration;
    const files = attachments.slice();
    mediaController = new AbortController();
    const signal = mediaController.signal;
    mediaBusy = true; refreshAttachments();
    loadingPanel.hidden = false; degradedPanel.hidden = true; resultsSection.hidden = true; mediaResults.hidden = true;
    analyzeBtn.disabled = true; fallbackSubmitBtn.disabled = false;
    const body = new FormData(); body.append("content", rawText);
    files.forEach(file => body.append("attachments", file, file.name));
    async function requestJson(url, options) {
      try {
        const response = await fetch(url, {...options, signal});
        return {status: response.status, body: await response.json()};
      } catch (_err) { return {status: 0, body: null}; }
    }
    const prior = followup && followup.media;
    const reusable = prior && sameAttachments(prior.files, files);
    const mediaPromise = reusable
      ? Promise.resolve({status: 200, body: {...prior.data, relationship_to_text: "", reused_observations: true}})
      : requestJson("/api/v1/media-bundle", {method:"POST",headers:{"X-Media-Consent":"yes"},body});
    const payload = {input_type:"text", content:rawText, language:languageSelect.value, country:"IN"};
    if (locationInput.value.trim()) payload.location = locationInput.value.trim();
    // Separate text extraction preserves the existing typed-evidence boundary. Run both concurrently.
    const textPromise = rawText ? requestJson("/api/v1/analyze", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)}) : Promise.resolve(null);
    const [media, text] = await Promise.all([mediaPromise, textPromise]);
    if (generation !== requestGeneration) return;
    mediaBusy = false; mediaController = null; refreshAttachments(); loadingPanel.hidden = true; analyzeBtn.disabled = false;
    const mediaSucceeded = media.status === 200 && media.body && media.body.request_status === "media_analysis";
    lastMedia = mediaSucceeded ? {files, data: media.body} : null;
    let typedResult = null;
    if (text) {
      if (text.status === 200 && text.body && text.body.request_status !== "error" && text.body.request_status !== "degraded_ai_unavailable") {
        typedResult = typedViewWithMedia(text.body, mediaSucceeded ? media.body : null);
        lastTypedSummary = text.body.summary || "";
        renderResults(typedResult);
        analysisModeNote.textContent = "Mode: typed-report verification only · " + (mediaSucceeded ? "unconfirmed attachment observations" : "attachment analysis unavailable; incomplete assessment");
      }
      else if (text.body && text.body.request_status === "degraded_ai_unavailable") showDegradedMessage(text.body.error && text.body.error.message, text.body.safety_screen_alert);
      else {
        document.getElementById("manual-guidance").open = true;
        showFormError((text.body && text.body.error && text.body.error.message) || "Typed report analysis failed. Use manual guidance.");
      }
    }
    if (mediaSucceeded) {
      // A failed text analysis may conceal conflicting hazards: withhold media precautions when text was supplied.
      const safeMedia = rawText && !typedResult ? {...media.body, conditional_guidance: [], typed_failed: true} : media.body;
      renderMediaResults(safeMedia, files, typedResult);
      if (typedResult) {
        analysisModeNote.textContent = "Written report · " + (media.body.reused_observations ? "Earlier unconfirmed media observations" : "Unconfirmed media observations");
        const questions = compactQuestions(typedResult.clarification_questions, media.body.questions, typedResult, rawText);
        appendSimpleListItems(clarificationList, questions, "No further questions available.");
        renderFollowup(document.getElementById("text-followup"), questions, true, undefined, true);
      }
    } else {
      renderMediaResults({possible_category:"unknown", observations:[], uncertainty:[]}, files, typedResult);
      mediaResultError.textContent = ((media.body && media.body.error && media.body.error.message) || "Attachment analysis failed.") + " Overall assessment is incomplete; use manual emergency guidance. Call 112 if anyone is in immediate danger.";
      document.getElementById("media-guidance-status").hidden = true;
      document.getElementById("manual-guidance").open = true;
    }
    if (text && !typedResult && followup && followup.previousSummary) {
      const note = "Previous typed assessment (not updated; do not treat as current): " + followup.previousSummary;
      mediaResultError.textContent = [mediaResultError.textContent, "Typed update failed.", note].filter(Boolean).join(" ");
      lastTypedSummary = followup.previousSummary;
    }
    if (!typedResult && !mediaResults.hidden) mediaResults.scrollIntoView({block:"start"});
  }

  function renderFallbackConditions() {
    if (!fallbackCategorySelect || !fallbackConditionsList || !bootstrap) {
      return;
    }
    clearChildren(fallbackConditionsList);
    const catId = fallbackCategorySelect.value;
    const category = (bootstrap.categories || []).find(function (c) {
      return c.category_id === catId;
    });
    const options = (category && category.manual_condition_options) || [];
    if (options.length === 0) {
      const p = document.createElement("p");
      p.className = "help-text";
      p.textContent = "No additional condition options for this category.";
      fallbackConditionsList.appendChild(p);
      return;
    }
    options.forEach(function (opt) {
      const label = document.createElement("label");
      label.className = "condition-item";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.name = "fallback_condition";
      checkbox.value = opt.id;
      const span = document.createElement("span");
      span.textContent = opt.label;
      label.appendChild(checkbox);
      label.appendChild(span);
      fallbackConditionsList.appendChild(label);
    });
  }

  if (fallbackCategorySelect) {
    fallbackCategorySelect.addEventListener("change", renderFallbackConditions);
    renderFallbackConditions();
  }

  function setUrgencyBadge(urgency, immediateDanger) {
    urgencyBadge.className = "status-pill";
    const level = (urgency || "unknown").toLowerCase();
    const map = {
      critical: "urgency-critical",
      high: "urgency-high",
      medium: "urgency-medium",
      low: "urgency-low",
      unknown: "urgency-unknown",
    };
    urgencyBadge.classList.add(map[level] || "urgency-unknown");
    const suffix = immediateDanger ? " (Immediate Danger)" : "";
    urgencyBadge.textContent = "Urgency: " + level.toUpperCase() + suffix;
  }

  function setVerificationBadge(status) {
    verificationBadge.className = "status-pill";
    if (status === "Source-supported") {
      verificationBadge.classList.add("verify-supported");
    } else if (status === "Needs confirmation") {
      verificationBadge.classList.add("verify-needs-confirm");
    } else {
      verificationBadge.classList.add("verify-unverified");
    }
    verificationBadge.textContent = "Guidance: " + (status || "Unverified");
  }

  function updateChecklistProgress() {
    const checkboxes = actionChecklist.querySelectorAll('input[type="checkbox"]');
    const checked = actionChecklist.querySelectorAll('input[type="checkbox"]:checked').length;
    checklistProgress.textContent = checked + " / " + checkboxes.length + " completed";
  }

  function intelText(tag, text, className) {
    const el = document.createElement(tag);
    el.textContent = String(text == null ? "" : text);
    if (className) el.className = className;
    return el;
  }

  function intelNode(container, title, subtitle, showDetail, semanticClass) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "intel-node";
    if (semanticClass) button.classList.add(semanticClass);
    button.setAttribute("aria-pressed", "false");
    button.appendChild(intelText("strong", title));
    if (subtitle) button.appendChild(intelText("span", subtitle));
    button.addEventListener("click", function () {
      const panel = container.closest(".intelligence-card");
      panel.querySelectorAll(".intel-node").forEach(function (item) {
        item.setAttribute("aria-pressed", "false");
      });
      button.setAttribute("aria-pressed", "true");
      showDetail();
    });
    container.appendChild(button);
    return button;
  }

  function renderIntelligence(data) {
    const actions = data.approved_actions || [];
    const facts = data.reported_facts || [];
    const dangers = data.danger_indicators || [];
    const risk = document.getElementById("risk-graph");
    const riskDetail = document.getElementById("risk-detail");
    const factNodes = document.getElementById("evidence-facts");
    const actionNodes = document.getElementById("evidence-actions");
    const evidenceDetail = document.getElementById("evidence-detail");
    [risk, riskDetail, factNodes, actionNodes, evidenceDetail].forEach(clearChildren);
    const center = document.createElement("div");
    center.className = "risk-center " + severityClass(data.urgency);
    center.appendChild(intelText("span", data.media_context ? "Typed-report advisory urgency" : "Advisory urgency"));
    center.appendChild(intelText("strong", String(data.urgency || "unknown").toUpperCase()));
    center.appendChild(intelText("span", String(data.category || "Unknown").replace(/_/g, " ")));
    risk.appendChild(center);
    const links = document.createElement("div");
    links.className = "risk-links";
    risk.appendChild(links);
    riskDetail.textContent = "Select a reported signal to see the supporting excerpt and advisory severity.";
    dangers.forEach(function (d) {
      intelNode(links, d.indicator || "Reported signal", String(d.severity || "unknown").toUpperCase(), function () {
        clearChildren(riskDetail);
        riskDetail.appendChild(intelText("strong", d.indicator || "Reported signal"));
        riskDetail.appendChild(intelText("p", d.evidence ? "Report quote: “" + d.evidence + "”" : "No report quote supplied."));
        riskDetail.appendChild(intelText("p", "Advisory severity: " + (d.severity || "unknown") + ". Interpretation not independently confirmed."));
      }, severityClass(d.severity));
    });
    if (!dangers.length) links.appendChild(intelText("p", "No extracted signal available. This does not establish safety."));
    evidenceDetail.textContent = "Select a node to inspect the exact recorded evidence or sources.";
    facts.forEach(function (f) {
      const status = data.ai_analyzed ? (f.evidence_verified_in_input ? "Quote matched" : "Quote unmatched") : "Manual selection";
      intelNode(factNodes, String(f.name || "Fact").replace(/_/g, " "), status, function () {
        clearChildren(evidenceDetail);
        evidenceDetail.appendChild(intelText("strong", status));
        evidenceDetail.appendChild(intelText("p", "Extracted value: " + (f.value || "Not supplied")));
        evidenceDetail.appendChild(intelText("p", "Recorded evidence: “" + (f.evidence || "Not supplied") + "”"));
        evidenceDetail.appendChild(intelText("p", "Matching a quote does not establish the accuracy of its interpretation."));
      });
    });
    actions.forEach(function (action) {
      const row = document.createElement("div"); row.className = "action-graph-row";
      const actionCell = document.createElement("div"); actionCell.className = "action-graph-action";
      const sourcesCell = document.createElement("div"); sourcesCell.className = "action-graph-sources";
      row.append(actionCell, sourcesCell); actionNodes.appendChild(row);
      intelNode(actionCell, action.title, String(action.priority || "unknown").toUpperCase(), function () {
        clearChildren(evidenceDetail);
        evidenceDetail.appendChild(intelText("strong", action.title));
        evidenceDetail.appendChild(intelText("p", action.instructions));
        const refs = action.source_references || [];
        if (!refs.length) evidenceDetail.appendChild(intelText("p", "No source references supplied."));
        refs.forEach(function (ref) {
          const p = document.createElement("p");
          const label = (ref.organization || "Source") + " — " + (ref.title || "Recorded reference");
          if (isSafeHttpsUrl(ref.url)) {
            const a = intelText("a", label);
            a.href = ref.url;
            a.target = "_blank";
            a.rel = "noopener noreferrer";
            p.appendChild(a);
          } else p.textContent = label;
          evidenceDetail.appendChild(p);
        });
      }, severityClass(action.priority));
      const refs = action.source_references || [];
      if (!refs.length) sourcesCell.appendChild(intelText("span", "No source reference", "help-text"));
      refs.forEach(function (ref) {
        intelNode(sourcesCell, ref.organization || "Source record", ref.title || "Recorded reference", function () {
          clearChildren(evidenceDetail);
          evidenceDetail.appendChild(intelText("strong", ref.title || "Source record"));
          evidenceDetail.appendChild(intelText("p", "Recorded for: " + action.title));
          if (isSafeHttpsUrl(ref.url)) {
            const link = intelText("a", "Open recorded source"); link.href = ref.url; link.target = "_blank"; link.rel = "noopener noreferrer"; evidenceDetail.appendChild(link);
          }
          if (ref.review_date) evidenceDetail.appendChild(intelText("p", "Recorded review date: " + ref.review_date));
        }, "source-graph-node");
      });
    });
    if (!facts.length) factNodes.appendChild(intelText("p", "No fact nodes available."));
    if (!actions.length) actionNodes.appendChild(intelText("p", "No approved action nodes available."));
  }

  function renderResults(data) {
    degradedPanel.hidden = true;
    resultsSection.hidden = false;

    analysisModeNote.textContent = data.ai_analyzed
      ? "AI-assisted · Source-checked guidance"
      : "Manual guidance · No AI analysis";

    setUrgencyBadge(data.urgency, data.immediate_danger);
    if (data.media_context) urgencyBadge.textContent = "Typed report urgency: " + String(data.urgency || "unknown").toUpperCase() + (data.immediate_danger ? " (Immediate Danger)" : "");
    setVerificationBadge(data.incident_verification_status);
    renderIntelligence(data);

    // Contradictions
    clearChildren(contradictionList);
    if (data.contradictions && data.contradictions.length > 0) {
      contradictionAlert.hidden = false;
      data.contradictions.forEach(function (c) {
        const li = document.createElement("li");
        const desc = c.description || "";
        const extra = c.user_reassurance && c.conflicting_danger
          ? " (Reassurance: '" + c.user_reassurance + "' vs Danger: '" + c.conflicting_danger + "')"
          : "";
        li.textContent = desc + extra;
        contradictionList.appendChild(li);
      });
    } else {
      contradictionAlert.hidden = true;
    }

    summaryText.textContent = data.summary || "";
    urgencyAdvisory.textContent = data.ai_analyzed ? "Advisory urgency, not professional triage. No warning does not mean safe." : (data.urgency_advisory_note || "");

    // Metadata list
    clearChildren(metaDl);
    const metaRows = [
      [data.media_context ? "Typed-report category" : "Category", data.category + (data.subcategory ? " (" + data.subcategory + ")" : "")],
      [
        "Additional hazard labels (advisory)",
        data.additional_categories && data.additional_categories.length
          ? data.additional_categories.join(", ")
          : "None",
      ],
      ["Temporality", data.temporality || "unclear"],
      ["Language Detected", data.detected_language || "unknown"],
    ];
    metaRows.forEach(function (pair) {
      const dt = document.createElement("dt");
      dt.textContent = pair[0];
      const dd = document.createElement("dd");
      dd.textContent = pair[1];
      metaDl.appendChild(dt);
      metaDl.appendChild(dd);
    });

    // Danger indicators
    clearChildren(dangerList);
    if (!data.danger_indicators || data.danger_indicators.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No specific danger indicator extracted (this does not confirm safety).";
      dangerList.appendChild(li);
    } else {
      data.danger_indicators.forEach(function (d) {
        const li = document.createElement("li");
        const ev = d.evidence ? ' [Evidence: "' + d.evidence + '"]' : "";
        li.textContent = "[" + String(d.severity || "high").toUpperCase() + "] " + d.indicator + ev;
        dangerList.appendChild(li);
      });
    }

    // Reported facts
    clearChildren(factsList);
    if (!data.reported_facts || data.reported_facts.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No discrete facts extracted from the report.";
      factsList.appendChild(li);
    } else {
      data.reported_facts.forEach(function (f) {
        const li = document.createElement("li");
        const statusText = f.evidence_verified_in_input ? "Matched in input" : "Unmatched in input";
        const ev = f.evidence ? ' (Quote: "' + f.evidence + '")' : "";
        li.textContent = f.name + ": " + f.value + ev + " — " + statusText;
        factsList.appendChild(li);
      });
    }

    // Action checklist
    clearChildren(actionChecklist);
    const actions = data.approved_actions || [];
    if (actions.length === 0) {
      noActionsNote.hidden = false;
      noActionsNote.textContent =
        "No source-supported steps matched this report. If anyone is in danger, call 112.";
    } else {
      noActionsNote.hidden = true;
      actions.forEach(function (act, idx) {
        const li = document.createElement("li");
        li.className = "action-item";

        const label = document.createElement("label");
        label.className = "action-item-label";

        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.id = "action-step-" + idx;
        checkbox.addEventListener("change", function () {
          li.classList.toggle("completed", checkbox.checked);
          updateChecklistProgress();
        });

        const content = document.createElement("div");

        const titleRow = document.createElement("div");
        titleRow.className = "action-title-row";

        const prioBadge = document.createElement("span");
        const prio = (act.priority || "high").toLowerCase();
        prioBadge.className = "priority-tag priority-" + prio;
        prioBadge.textContent = prio;

        const titleSpan = document.createElement("strong");
        titleSpan.textContent = act.title;

        titleRow.appendChild(prioBadge);
        titleRow.appendChild(titleSpan);

        const instrP = document.createElement("p");
        instrP.className = "action-instructions";
        instrP.textContent = act.instructions;

        const srcP = document.createElement("div");
        srcP.className = "action-sources";
        const refCount = (act.source_references || []).length;
        srcP.textContent = refCount ? refCount + (refCount === 1 ? " recorded source" : " recorded sources") + " · See evidence graph" : (act.verification_status || "Source unavailable");

        content.appendChild(titleRow);
        content.appendChild(instrP);
        content.appendChild(srcP);

        label.appendChild(checkbox);
        label.appendChild(content);
        li.appendChild(label);
        actionChecklist.appendChild(li);
      });
    }
    updateChecklistProgress();

    // Clarifications & missing info
    const questions = compactQuestions(data.clarification_questions, [], data, situationInput.value);
    appendSimpleListItems(clarificationList, questions, "No further question flagged. Add new details if needed.");
    renderFollowup(document.getElementById("text-followup"), data.ai_analyzed ? questions : [], attachments.length > 0, undefined, data.ai_analyzed === true);
    const missingCombined = Array.from(new Set([].concat(data.missing_information || [], data.uncertain_information || [])));
    appendSimpleListItems(missingList, missingCombined, "No critical omissions flagged.");

    // Sources
    clearChildren(sourcesList);
    const seenUrls = new Set();
    actions.forEach(function (act) {
      (act.source_references || []).forEach(function (ref) {
        if (!ref.url || seenUrls.has(ref.url)) {
          return;
        }
        seenUrls.add(ref.url);
        const li = document.createElement("li");
        if (isSafeHttpsUrl(ref.url)) {
          const link = document.createElement("a");
          link.href = ref.url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = ref.organization + " — " + ref.title;
          li.appendChild(link);
          const span = document.createElement("span");
          span.textContent = " (Reviewed: " + ref.review_date + ", Scope: " + ref.geographical_region + ")";
          li.appendChild(span);
        } else {
          li.textContent = ref.organization + " — " + ref.title;
        }
        sourcesList.appendChild(li);
      });
    });
    if (seenUrls.size === 0) {
      const li = document.createElement("li");
      li.textContent = "No matching guidance sources. Official 112 reference is above.";
      sourcesList.appendChild(li);
    }

    // Surface only situation-specific constraints; generic safety notices are contextual in the template.
    const notices = [];
    const limitations = data.limitations || [];
    if (limitations.some(item => item.includes("outside the Emergency"))) notices.push("Outside supported emergency categories.");
    if (["historical", "hypothetical", "negated"].includes(data.temporality)) notices.push("Active emergency steps may not apply to this report.");
    if ((data.verification_results || {}).withheld_actions?.length) notices.push("Some actions were withheld by safety or source checks.");
    if (limitations.some(item => item.includes("identifier text was redacted"))) notices.push("Potential private identifier removed before AI analysis.");
    if (limitations.some(item => item.includes("preloaded browser fallback"))) notices.push("Offline: previously loaded guidance only.");
    appendSimpleListItems(assessmentNotices, notices, "");
    assessmentNotices.hidden = !notices.length;

    resultsSection.scrollIntoView({ behavior: "auto", block: "start" });
  }

  function showDegradedMessage(message, safetyAlert) {
    document.getElementById("manual-guidance").open = true;
    resultsSection.hidden = true;
    degradedPanel.hidden = false;
    degradedMessageEl.textContent =
      message ||
      "AI analysis is temporarily unavailable. You can still access essential emergency assistance below.";

    clearChildren(degradedScreeningEl);
    if (safetyAlert && safetyAlert.screening_note) {
      degradedScreeningEl.hidden = false;
      const strong = document.createElement("strong");
      strong.textContent = safetyAlert.immediate_danger_suspected
        ? "Immediate Safety Screening Alert: "
        : "Safety Screening Note: ";
      const textNode = document.createTextNode(safetyAlert.screening_note);
      degradedScreeningEl.appendChild(strong);
      degradedScreeningEl.appendChild(textNode);
    } else {
      degradedScreeningEl.hidden = true;
    }

    // Pre-select matched category in manual fallback if screening recognized one
    if (
      safetyAlert &&
      safetyAlert.matched_categories &&
      safetyAlert.matched_categories.length > 0 &&
      fallbackCategorySelect
    ) {
      fallbackCategorySelect.value = safetyAlert.matched_categories[0];
      renderFallbackConditions();
    }
  }

  function runOfflineBootstrapFallback(categoryId, locationVal) {
    if (!bootstrap) {
      showDegradedMessage(
        "Server unreachable and preloaded fallback data is unavailable. Call 112 immediately for emergencies.",
        null
      );
      return;
    }
    const categoryMeta = (bootstrap.categories || []).find(function (c) {
      return c.category_id === categoryId;
    });
    const baseActions = (bootstrap.fallback_actions && bootstrap.fallback_actions[categoryId]) || [];
    const offlineResponse = {
      ai_analyzed: false,
      urgency: "high",
      immediate_danger: true,
      category: categoryId,
      subcategory: "general",
      additional_categories: [],
      temporality: "current",
      detected_language: "manual",
      summary:
        "Offline Manual Fallback for " +
        ((categoryMeta && categoryMeta.display_name) || categoryId) +
        (locationVal ? " in " + locationVal : "") +
        ". Displaying previously loaded pan-India reviewed actions without network or AI calls.",
      urgency_advisory_note:
        "Advisory fallback urgency; call 112 immediately if anyone is in danger.",
      incident_verification_status: baseActions.length > 0 ? "Source-supported" : "Unverified",
      danger_indicators: [],
      contradictions: [],
      reported_facts: [
        {
          name: "manual_selected_category",
          value: (categoryMeta && categoryMeta.display_name) || categoryId,
          evidence: "Preloaded offline manual selection",
          evidence_verified_in_input: true,
        },
      ],
      approved_actions: baseActions,
      clarification_questions: (categoryMeta && categoryMeta.clarification_prompts) || [],
      missing_information: locationVal ? [] : ["City, district, or state (optional)"],
      uncertain_information: ["Offline mode: live server and AI verification unavailable."],
      limitations: [
        "Generated from preloaded browser fallback cache during temporary network disconnection.",
        "Checking checklist items tracks personal steps only and does not contact authorities.",
      ],
      verification_results: {
        withheld_actions: [],
        stages: [
          {
            stage_name: "Offline preloaded fallback",
            passed: true,
            detail: "Loaded verified pan-India baseline actions embedded at initial page load.",
          },
        ],
        independent_fact_check_disclaimer:
          "Preloaded guidance is sourced from reviewed official portals; it does not verify real-world conditions.",
      },
    };
    renderResults(offlineResponse);
  }

  if (analyzeForm) {
    analyzeForm.addEventListener("submit", function (event) {
      event.preventDefault();
      showFormError("");

      const rawText = situationInput ? situationInput.value.trim() : "";
      const followup = pendingFollowup; pendingFollowup = null;
      if (!followup) { lastMedia = null; lastTypedSummary = ""; }
      if (attachments.length) { analyzeWithAttachments(rawText, followup); return; }
      mediaResults.hidden = true;
      if (!rawText) {
        showFormError("Please describe the situation before clicking Analyze Situation.");
        if (situationInput) {
          situationInput.focus();
        }
        return;
      }
      if (rawText.length > maxTextLength) {
        showFormError("Input exceeds the maximum length of " + maxTextLength + " characters.");
        return;
      }

      const generation = ++requestGeneration;
      loadingPanel.hidden = false;
      degradedPanel.hidden = true;
      resultsSection.hidden = true;
      analyzeBtn.disabled = true;
      // Manual guidance remains available while AI is processing.
      fallbackSubmitBtn.disabled = false;

      const payload = {
        input_type: "text",
        content: rawText,
        language: languageSelect ? languageSelect.value : "auto",
        country: "IN",
      };
      const locVal = locationInput ? locationInput.value.trim() : "";
      if (locVal) {
        payload.location = locVal;
      }

      fetch("/api/v1/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (resp) {
          return resp.json().then(function (body) {
            return { status: resp.status, body: body };
          });
        })
        .then(function (res) {
          if (generation !== requestGeneration) return;
          loadingPanel.hidden = true;
          analyzeBtn.disabled = false;
          fallbackSubmitBtn.disabled = false;

          if (res.status === 200 && res.body && res.body.request_status !== "error") {
            lastTypedSummary = res.body.summary || "";
            renderResults(res.body);
          } else if (res.body && res.body.request_status === "degraded_ai_unavailable") {
            showDegradedMessage(
              res.body.error && res.body.error.message,
              res.body.safety_screen_alert
            );
            if (followup && followup.previousSummary) degradedMessageEl.appendChild(document.createTextNode(" Previous typed assessment (not updated; do not treat as current): " + followup.previousSummary));
          } else {
            const errMsg =
              (res.body && res.body.error && res.body.error.message) ||
              "Could not process the request. Please check your input or use Manual Fallback below.";
            if (res.status >= 500 || res.status === 429) document.getElementById("manual-guidance").open = true;
            showFormError(errMsg + (followup && followup.previousSummary ? " Previous typed assessment (not updated): " + followup.previousSummary : ""));
          }
        })
        .catch(function () {
          if (generation !== requestGeneration) return;
          loadingPanel.hidden = true;
          analyzeBtn.disabled = false;
          fallbackSubmitBtn.disabled = false;
          setOnlineStatusBanner();
          showDegradedMessage(
            "Network or server connection failed. Call 112 for emergencies or select a category in Manual Emergency Fallback below." + (followup && followup.previousSummary ? " Previous typed assessment (not updated; do not treat as current): " + followup.previousSummary : ""),
            null
          );
        });
    });
  }

  if (fallbackSubmitBtn) {
    fallbackSubmitBtn.addEventListener("click", function () {
      const catId = fallbackCategorySelect ? fallbackCategorySelect.value : "flood";
      const locVal = fallbackLocationInput ? fallbackLocationInput.value.trim() : "";
      const selectedConditions = [];
      fallbackConditionsList
        .querySelectorAll('input[type="checkbox"]:checked')
        .forEach(function (cb) {
          selectedConditions.push(cb.value);
        });

      const generation = ++requestGeneration;
      loadingPanel.hidden = false;
      degradedPanel.hidden = true;
      resultsSection.hidden = true;
      analyzeBtn.disabled = true;
      fallbackSubmitBtn.disabled = true;

      const payload = {
        category: catId,
        country: "IN",
        confirmed_conditions: selectedConditions,
      };
      if (locVal) {
        payload.location = locVal;
      }

      fetch("/api/v1/fallback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then(function (resp) {
          return resp.json().then(function (body) {
            return { status: resp.status, body: body };
          });
        })
        .then(function (res) {
          if (generation !== requestGeneration) return;
          loadingPanel.hidden = true;
          analyzeBtn.disabled = false;
          fallbackSubmitBtn.disabled = false;
          if (res.status === 200 && res.body) {
            renderResults(res.body);
          } else {
            runOfflineBootstrapFallback(catId, locVal);
          }
        })
        .catch(function () {
          if (generation !== requestGeneration) return;
          loadingPanel.hidden = true;
          analyzeBtn.disabled = false;
          fallbackSubmitBtn.disabled = false;
          setOnlineStatusBanner();
          runOfflineBootstrapFallback(catId, locVal);
        });
    });
  }
})();
