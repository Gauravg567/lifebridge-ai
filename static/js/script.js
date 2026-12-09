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
  const limitationsList = document.getElementById("limitations-list");
  const verificationDisclaimer = document.getElementById("verification-disclaimer");
  const withheldList = document.getElementById("withheld-list");
  const stagesList = document.getElementById("stages-list");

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
    verificationBadge.textContent = "Verification: " + (status || "Unverified");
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

  function intelNode(container, title, subtitle, showDetail) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "intel-node";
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
  }

  function renderIntelligence(data) {
    const vr = data.verification_results || {};
    const actions = data.approved_actions || [];
    const facts = data.reported_facts || [];
    const dangers = data.danger_indicators || [];
    const risk = document.getElementById("risk-graph");
    const riskDetail = document.getElementById("risk-detail");
    const factNodes = document.getElementById("evidence-facts");
    const actionNodes = document.getElementById("evidence-actions");
    const evidenceDetail = document.getElementById("evidence-detail");
    document.getElementById("intel-approved").textContent = actions.length;
    document.getElementById("intel-withheld").textContent = (vr.withheld_actions || []).length;
    document.getElementById("intel-stages").textContent = (vr.stages || []).length;
    document.getElementById("intel-matched").textContent = data.ai_analyzed && Number.isInteger(vr.evidence_matched_count)
      ? vr.evidence_matched_count : "—";
    [risk, riskDetail, factNodes, actionNodes, evidenceDetail].forEach(clearChildren);
    const center = document.createElement("div");
    center.className = "risk-center";
    center.appendChild(intelText("span", "Advisory urgency"));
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
      });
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
      intelNode(actionNodes, action.title, String(action.priority || "unknown").toUpperCase(), function () {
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
      });
    });
    if (!facts.length) factNodes.appendChild(intelText("p", "No fact nodes available."));
    if (!actions.length) actionNodes.appendChild(intelText("p", "No approved action nodes available."));
  }

  function renderResults(data) {
    degradedPanel.hidden = true;
    resultsSection.hidden = false;

    analysisModeNote.textContent = data.ai_analyzed
      ? "Mode: Gemini structured extraction + 14-stage deterministic verification"
      : "Mode: Manual fallback (no AI analysis; curated guidance)";

    setUrgencyBadge(data.urgency, data.immediate_danger);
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
    urgencyAdvisory.textContent = data.urgency_advisory_note || "";

    // Metadata list
    clearChildren(metaDl);
    const metaRows = [
      ["Category", data.category + (data.subcategory ? " (" + data.subcategory + ")" : "")],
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
        "No verified action steps were approved for this input. Please review the limitations below or call 112 for direct assistance.";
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
        const orgNames = (act.source_references || [])
          .map(function (r) {
            return r.organization + " (reviewed " + r.review_date + ")";
          })
          .join("; ");
        srcP.textContent = "Recorded source: " + (orgNames || act.verification_status);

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
    appendSimpleListItems(
      clarificationList,
      data.clarification_questions,
      "No immediate clarification questions needed."
    );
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
      li.textContent = "No domain-specific guidance sources matched this request. Official 112 ERSS reference remains available above.";
      sourcesList.appendChild(li);
    }

    appendSimpleListItems(limitationsList, data.limitations, "Standard decision-support limitations apply.");

    // Audit trail
    const vr = data.verification_results || {};
    verificationDisclaimer.textContent = vr.independent_fact_check_disclaimer || "";

    clearChildren(withheldList);
    const withheld = vr.withheld_actions || [];
    if (withheld.length === 0) {
      const li = document.createElement("li");
      li.textContent = "No candidate actions were withheld.";
      withheldList.appendChild(li);
    } else {
      withheld.forEach(function (w) {
        const li = document.createElement("li");
        li.textContent = (w.title || w.action_id) + ": " + w.reason;
        withheldList.appendChild(li);
      });
    }

    clearChildren(stagesList);
    (vr.stages || []).forEach(function (st) {
      const li = document.createElement("li");
      const mark = st.passed ? "PASS" : "INFO";
      li.textContent = "[" + mark + "] " + st.stage_name + " — " + st.detail;
      stagesList.appendChild(li);
    });

    resultsSection.scrollIntoView({ behavior: "auto", block: "start" });
  }

  function showDegradedMessage(message, safetyAlert) {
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
            renderResults(res.body);
          } else if (res.body && res.body.request_status === "degraded_ai_unavailable") {
            showDegradedMessage(
              res.body.error && res.body.error.message,
              res.body.safety_screen_alert
            );
          } else {
            const errMsg =
              (res.body && res.body.error && res.body.error.message) ||
              "Could not process the request. Please check your input or use Manual Fallback below.";
            showFormError(errMsg);
          }
        })
        .catch(function () {
          if (generation !== requestGeneration) return;
          loadingPanel.hidden = true;
          analyzeBtn.disabled = false;
          fallbackSubmitBtn.disabled = false;
          setOnlineStatusBanner();
          showDegradedMessage(
            "Network or server connection failed. Call 112 for emergencies or select a category in Manual Emergency Fallback below.",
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
