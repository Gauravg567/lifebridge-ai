# LifeBridge AI — From Chaos to Verified Action

> **Hackathon prototype | Multimodal | India | Deployed on Vercel**
>
> **[Live application](https://lifebridge-ai-one.vercel.app/) · [Public repository](https://github.com/Gauravg567/lifebridge-ai)**
> Not a substitute for emergency responders or professional medical advice. In an emergency, contact 112 directly; do not wait for AI analysis.

LifeBridge AI is a stateless, pan-India emergency and disaster decision-support web application built for the **PromptWars × Macbease** challenge (**"From Chaos to Action: The Gemini Life Bridge"**). It converts unstructured, informal, incomplete, and multilingual incident reports, photographs and voice notes into structured situational assessments and **action checklists screened by deterministic rules against a curated knowledge base** — while remaining usable through India's **112** emergency helpline and a **Gemini-free manual fallback mode** even if AI services fail or disconnect.

---

## 1. Official Challenge Alignment

- **Challenge:** From Chaos to Action: The Gemini Life Bridge
- **Chosen Vertical (Provisional):** **Emergency and Disaster Response** (`emergency_and_disaster_response`, configurable in [`modules/incident_categories.json`](modules/incident_categories.json)). *Note: Because the official competition vertical list was not supplied in the workspace brief, this vertical is flagged as provisional in the configuration and API responses pending confirmation before final submission.*
- **Primary Persona:** Ordinary citizens anywhere in India (all **28 States and 8 Union Territories**) facing stressful, ambiguous, or potentially dangerous situations.

---

## 2. Problem Addressed & Main Innovation

### Problem
People experiencing emergencies rarely write clean reports. Messages are messy, misspelled, written in English, Hindi, or Hinglish, contain multiple overlapping hazards, omit locations, or downplay life-threatening conditions. Relying on raw LLM prose alone risks hallucinated facts, invented emergency phone numbers, conflicting rescue steps, or complete failure during API outages.

### Key Innovations
1. **Minimized-Danger & Contradiction Detection:** Recognizes when a user reassures safety while simultaneously reporting physical danger (e.g., *"I am fine, but the water is rising and I cannot open the door"*), without relying on hardcoded sample responses. Contextual screening also checks for historical, hypothetical, and negated statements.
2. **14-Stage Deterministic Verification Engine:** Gemini is used for structured extraction; final action instructions and verification status come from the backend, not free-form model advice. Backend verification checks input evidence quotes, sanitizes unauthorized phone numbers, resolves multi-hazard conflicts (e.g., suppressing earthquake "stay indoors" when active fire evacuation is needed), enforces source review expiry dates, and withholds regional actions if location applicability cannot be confirmed.
3. **Risk Reasoning Graph (RRG):** Interactive visualization of reported danger indicators and advisory urgency; select a node to inspect its evidence.
4. **Evidence Intelligence Graph:** Inspect matched report excerpts and the source references associated with approved actions. These are traceability views, not proof of causality or independent fact verification.
5. **Next Best Questions:** Non-blocking safety-focused clarifications and an experimental reassessment interface. Media-first updates require explicit user confirmation of incident context; unchanged attachment observations can be reused. Contextual question filtering removes only narrowly defined duplicate or already answered prompts.
6. **Resilience During AI Outages & Brief Disconnections:** Provides always-accessible click-to-call **112** (`tel:112`), immediate pre-Gemini safety screening, and a zero-AI **Manual Emergency Fallback** backed by preloaded curated pan-India guidance.
7. **Multimodal evidence:** A unified attachment composer, local media previews, per-attachment relevance assessment, comparison with typed reports, and conditional source-linked precautions. Media observations remain explicitly unconfirmed.

---

## 3. Implemented vs. Planned Features

### Implemented (Current Prototype)
- Unstructured text analysis (`POST /api/v1/analyze`) supporting English, Hindi (Devanagari), and Hinglish.
- Multimodal analysis (`POST /api/v1/media-bundle`) of up to three attachments: JPEG/JPG, PNG, WebP images (3 MB each) and WAV, MP3, MPEG/MPGA audio, OGG/Opus audio (1.5 MB each), with a combined 4 MB attachment limit. MPEG video is not supported. File signatures and size are checked before Gemini processing.
- Single Analyze Situation submission, individual removal, complete reset, consent before transmission, and local media previews. Image-only, audio-only and combined reports are supported.
- Gemini assesses all attached media in one media request; a combined typed report also uses the separate text pipeline. Media relevance is assessed after submission, not before the API call; authenticity and AI-generation detection are not reliable capabilities.
- Real Google Gemini integration via the official `google-genai` SDK (`gemini-3.5-flash-lite` default, configurable via `GEMINI_MODEL`) with strict JSON schema output.
- Immediate pre-Gemini safety screening and contradiction detection (`services/safety_screen.py`).
- 14-stage deterministic verification engine (`services/verifier.py`) with explicit statuses: `Source-supported`, `Needs confirmation`, `Unverified`, and `Verification unavailable`.
- Curated pan-India knowledge base (`knowledge_base/sources.json`, `knowledge_base/actions.json`, `knowledge_base/emergency_contacts.json`) covering 7 incident categories: Floods, Fire & Gas Leaks, Trapped/Structural Collapse, Medical Emergencies, Road Traffic Crashes, Natural Disasters (Earthquake, Cyclone, Landslide), and Dangerous Infrastructure.
- Independent zero-AI Manual Emergency Fallback (`POST /api/v1/fallback`) plus browser-embedded bootstrap fallback data for brief disconnections after initial load.
- Always-accessible **112** click-to-call (`tel:112`) and copy-number controls across all states (before input, during loading, during outages, and in fallback mode).
- Interactive risk and evidence dashboards using the existing API response, without extra Gemini calls.
- Next Best Questions and explicit uncertainty, withholding reasons and audit trail.
- Interactive personal checklist (with explicit reminder that checking items does not contact authorities).
- Hardened Flask API with strict input/byte validation, security headers (CSP without `unsafe-inline`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/*`), same-origin checks, and instance-local rate limiting.
- Vercel deployment configuration (`vercel.json`, `.python-version`, `public/static/`) and optional container deployment (`Dockerfile`, non-root Python 3.12-slim, Gunicorn).

### Planned / Future Scope
- Video and live traffic/weather feeds; not implemented.
- Independent action-level evidence review and broader live outage/follow-up coverage.
- Additional regional Indian language packs beyond English, Hindi, and Hinglish.

---

## 4. Architecture & Application Workflow

```text
User: text / photos / voice notes / combined inputs
  ├── Always visible: 112 panel and manual fallback
  ├── Text path: input validation and safety screening
  │     └── Gemini structured extraction → domain routing
  │         → deterministic verification → prioritized checklist
  ├── Media path: consent, file count/size/signature validation
  │     └── Gemini media bundle → relevance and unconfirmed observations
  │         → category-level conditional precautions and evidence view
  └── Dashboard: text assessment, media observations, comparison,
      interactive risk/evidence nodes, questions and limitations
      API failure → degraded notice and manual fallback
```

The browser combines the presentation, not the evidence trust levels. The text verifier does not independently authenticate media, and media observations are never promoted to matched text quotes. A mixed submission normally requires two logical Gemini calls. Reassessment can resubmit attachments; unchanged-media caching is not implemented.

### Project Structure

```text
lifebridge-ai/
├── app.py                     # Flask app factory, API routes, headers, rate limiter
├── config.py                  # Non-secret configuration & dynamic env helpers
├── schemas.py                 # Pydantic contracts for requests, Gemini output, KB, responses
├── requirements.txt           # Production runtime dependencies
├── requirements-dev.txt       # Development, test, and security tooling
├── Dockerfile                 # Non-root Python 3.12 Gunicorn container for optional self-hosting
├── vercel.json               # Vercel function configuration
├── .python-version           # Python 3.12
├── public/static/            # CDN copies of CSS and JavaScript
├── .dockerignore
├── .gitignore
├── modules/
│   └── incident_categories.json
├── knowledge_base/
│   ├── emergency_contacts.json
│   ├── sources.json
│   └── actions.json
├── services/
│   ├── action_generator.py
│   ├── analyzer.py
│   ├── domain_router.py
│   ├── gemini_service.py
│   ├── input_validator.py
│   ├── knowledge_service.py
│   ├── media_input.py
│   ├── media_service.py
│   ├── media_bundle.py
│   ├── safety_screen.py
│   └── verifier.py
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   └── js/script.js
└── tests/
    ├── conftest.py
    ├── test_api.py
    ├── test_dashboard_safety.py
    ├── test_gemini_service.py
    ├── test_resilience.py
    ├── test_safety.py
    ├── test_security.py
    ├── test_validation.py
    └── test_verification.py
```

---

## 5. Verification Algorithm & Knowledge-Base Methodology

### 14-Stage Deterministic Verification (text path)
1. Validate HTTP payload size, content type, and request schema.
2. Validate structured extraction schema (or manual fallback request).
3. Match extracted evidence quotes against normalized user text; flag unmatched claims.
4. Analyze temporality (`current`, `historical`, `hypothetical`, `negated`, `unclear`) and minimization contradictions; escalate suppressed urgency when physical danger conflicts with user reassurance.
5. Route primary and concurrent incident categories against `modules/incident_categories.json`.
6. Retrieve candidate reviewed actions from `knowledge_base/actions.json`.
7. Look up supporting source records in `knowledge_base/sources.json`.
8. Check geographical applicability (`IN` pan-India vs. regional confirmation; withhold region-dependent advice like coastal storm-surge alerts when location is unconfirmed).
9. Verify action prerequisites (e.g., `smoke_present`, `thermal_burn`, `earthquake_active`); withhold subtype actions when required context is missing and request clarification.
10. Apply safety exclusions and resolve multi-hazard conflicts (e.g., suppressing earthquake "stay indoors" when active fire requires evacuation).
11. Verify source `active` status, `review_status == "reviewed"`, explicit `supported_action_ids` mapping, and `review_expires_at` against the current date.
12. Approve only passing actions; record explicit withholding reasons for transparency.
13. Sort approved actions by priority (`critical` > `high` > `medium` > `low`).
14. Assign overall verification status (`Source-supported`, `Needs confirmation`, `Unverified`, or `Verification unavailable`).

### Reference Sources in the Curated Knowledge Base

The uploaded knowledge base contains 29 action records, 11 source records and one national emergency contact. Review/expiry fields are internal metadata, not external certification. The preliminary audit found two reciprocal mapping mismatches (gas-leak guidance referencing `src_ndma_earthquake`, and electrical-infrastructure guidance referencing `src_ndma_sachet_flood`), broad homepage citations and unverified action-level applicability. Full independent expert review remains necessary. See [SOURCE_REVIEW.md](SOURCE_REVIEW.md) for the findings and suggested more specific references.
- **Ministry of Home Affairs (MHA), Govt. of India — ERSS 112:** <https://www.mha.gov.in/emergency-response-support-system-erss>
- **National Disaster Management Authority (NDMA) & SACHET:** <https://www.ndma.gov.in/> and <https://sachet.ndma.gov.in/>
- **India Meteorological Department (IMD):** <https://mausam.imd.gov.in/>
- **Ministry of Health and Family Welfare (MoHFW):** <https://www.mohfw.gov.in/>
- **World Health Organization (WHO):** Fact sheets and topic portals for [Burns](https://www.who.int/news-room/fact-sheets/detail/burns), [Drowning](https://www.who.int/news-room/fact-sheets/detail/drowning), [Road Traffic Injuries](https://www.who.int/news-room/fact-sheets/detail/road-traffic-injuries), [Floods](https://www.who.int/health-topics/floods), [Heatwaves](https://www.who.int/health-topics/heatwaves), and [Landslides](https://www.who.int/health-topics/landslides).

---

## 6. Local Installation & Environment Variables

### Prerequisites
- Python 3.12+

### Setup
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Environment Variables (Never commit real values)
- `GEMINI_API_KEY`: Google Gemini API key (optional for manual fallback/tests; required for live AI extraction).
- `GEMINI_MODEL`: Optional model override (default: `gemini-3.5-flash-lite`).
- `GEMINI_TIMEOUT_MS`: API timeout in milliseconds (default: `15000`).
- `GEMINI_MAX_OUTPUT_TOKENS`: Max output tokens per call (default: `1400`).
- `GEMINI_MAX_RETRIES`: Bounded transient retry count (default: `1`).
- `MAX_TEXT_LENGTH`: Maximum input character length (default: `5000`).
- `RATE_LIMIT_MAX_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS`: Instance-local sliding window limits (defaults: `20` / `60`).
- `TRUST_PROXY_HEADERS`: Default: `false`. Enable only after validating the hosting platform’s trusted proxy behavior.
- `PORT`: HTTP listen port (default: `8080`).

### Run Locally
```bash
python app.py
# Or production WSGI (Linux/container):
gunicorn --bind 0.0.0.0:8080 --workers 1 --threads 8 --timeout 60 app:app
```

---

## 7. Testing & Actual Verification Results

### Run Automated Suite
```bash
# Mocked unit, integration, resilience, and security suite (no API key needed)
pytest -q -k "not test_live_gemini_integration_optional"

# Optional live integration (requires configured API key and network access)
pytest tests/test_gemini_service.py::test_live_gemini_integration_optional -q

# Static lint & security checks
ruff check .
bandit -r app.py config.py schemas.py services
node --test tests/test_media_reliability.cjs tests/test_final_questions.cjs
pip-audit -r requirements.txt
```

### Observed Results (9–10 December 2026, IST)

| Check | Observed result |
|---|---|
| Network-independent pytest, reliability patch (local) | 107 passed, 1 deselected (1.69 s) |
| Optional live text integration (local retest) | 1 passed (2.96 s) |
| JavaScript reliability tests, final refinement (isolated) | 15 passed; final local rerun pending |
| Browser simulation, final refinement | Text, media, follow-up, graphs, failure and manual fallback; responsive at 390/768/1440 px |
| Ruff | All checks passed |
| Bandit | No findings in 3,027 lines scanned (reliability patch) |
| Gitleaks history scan | No leaks detected in 3 commits |
| Tracked file size before documentation update | 45 files; 0.418 MiB |
| Branch | `main` |
| Vercel deployment | Production Ready, commit `09cd6d1`, 13 s build |
| Live text, image, MP3, MPEG and mixed inputs | Successful examples observed during development |
| Live media reliability | Local media analysis succeeded after reliability patch; upstream errors remain possible |
| Follow-up context | Corrected in tested flood scenario; reliability and question-filter tests pass |
| Public homepage | Accessible at the stable Vercel URL |

The live text integration passed after local DNS connectivity was restored. The latest frontend refinement was tested with simulated API responses; final local and public live regression runs are still required. The recorded results are not a claim of full end-to-end coverage or security certification. An automated accessibility audit and final dependency audit are not established for the final revision.

---

## 8. Accessibility Features

Targeting WCAG 2.2 Level AA practices:
- Semantic HTML5 landmarks (`header`, `main`, `section`, `footer`), skip-to-content link, and single `<h1>` heading hierarchy.
- Explicit `<label for="...">` associations, keyboard-accessible controls, high-contrast `3px` `:focus-visible` outlines, and `44px+` touch targets.
- Urgency and verification badges pair color with explicit text labels and distinct border styling (no color-only status communication).
- `aria-live` announcements for clipboard copy confirmation, loading states, form errors, and analysis updates.
- `prefers-reduced-motion: reduce` support and responsive single-column mobile layout.

---

## 9. Vercel Deployment

**Deployment status:** Production deployment Ready at commit `09cd6d1` (before this documentation update). The stable public homepage was independently accessible; live interactive validation is partial.

The Flask app exports `app = create_app()` from root `app.py`. Vercel can detect Flask and run it as a Python function. `.python-version` specifies Python 3.12; `vercel.json` configures function duration and required data/template inclusion. `public/static/` contains copies of the original local static assets.

The original challenge brief specified Google Cloud Run. This project uses Vercel; Cloud Run compliance is not established.

### Deploy from GitHub

1. Commit only reviewed, secret-free project files and push the `main` branch.
2. Sign in to Vercel, import the repository, select Flask (or accept automatic framework detection), and keep the repository root as the project root.
3. Under Environment Variables, add `GEMINI_API_KEY` for Production using the actual key in the Vercel dashboard only. Optionally configure `GEMINI_MODEL` if needed. Never put the key in frontend JavaScript, the README, Git history or `vercel.json`.
4. Deploy, inspect build and runtime logs, then test the production HTTPS URL. If variables change, redeploy.
5. Verify the home page, `/health`, static assets, fictional Hinglish analysis, clickable evidence and risk nodes, checklist, manual fallback and safe error behavior. Verify the URL in a signed-out browser; do not place a real emergency call during testing.

When editing frontend files, keep `public/static/` synchronized with `static/`. From Windows PowerShell at the project root:

```powershell
Copy-Item -Path static\* -Destination public\static -Recurse -Force
```

Official deployment guide: <https://vercel.com/docs/frameworks/backend/flask>.

**Stable public URL:** <https://lifebridge-ai-one.vercel.app/>

---

## 10. Assumptions & Known Limitations

- **Provisional Vertical:** Emergency and Disaster Response is assumed pending official vertical confirmation.
- **No Real-World Fact Verification:** Evidence matching verifies quotes against the user's submitted text; LifeBridge AI cannot verify whether a reported event occurred in reality.
- **No Automated Dispatch:** Clicking checklist items or submitting a report never contacts 112 or emergency services automatically; users must initiate calls via `tel:112` or dial directly.
- **Instance-Local Rate Limiting:** In-memory sliding-window throttling is instance-local, not a global rate limit. Serverless scaling can bypass per-instance limits; public abuse and API quota exhaustion remain risks. Hosting and Gemini usage are subject to provider limits and potential charges.
- **Limited Offline Resilience:** First-time page access and Gemini AI analysis require internet connectivity; only previously loaded 112 contact info and baseline manual fallback guidance remain usable during temporary disconnections.
- **Verification scope:** A matched quote is not proof of a correct interpretation, and internal source mappings do not guarantee clinical or emergency applicability. This prototype needs independent expert review before real-world emergency use.
- **Unexecuted checks:** Full final production functional regression, automated accessibility audits, and independent action-level safety validation remain pending.
- **Input scope:** Text, photographs and uploaded voice notes; video, live microphone recording and live external data feeds are not implemented.
- **Reassessment boundaries:** Media-only incident context requires explicit user confirmation. Unchanged observations can be reused without a new media call, but remain unconfirmed; their comparison with updated text is not rerun. Retry and regression checks reduce the previous failure mode, but outages, incomplete or inaccurate assessments remain possible. Do not interpret LOW urgency as an all-clear.
- **Media authenticity:** No independent authentication, reliable AI-image detection, or proof of a shared incident across attachments. Agreement is consistency, not verification.
- **Sources and live alerts:** No live alert retrieval or independent incident verification. Source review metadata and rule checks do not guarantee that every action is appropriate.
- **Privacy:** Avoid submitting real personal or medical details in demonstrations. Gemini processes submitted text and consented attachments; files may contain private information and metadata, and limited redaction does not guarantee anonymization. No durable incident storage is intended by the application; provider processing is subject to provider terms.

## Final performance and maintainability increment

- Request-local evidence preparation avoids repeatedly normalizing the entire report; no incident cache is shared between users.
- The startup knowledge catalog is indexed by category; candidate order, country filters and safety checks are unchanged.
- Only static Pydantic schema definitions are memoized, with a fresh copy supplied per request. Per-request Gemini clients are closed on success and failure.
- Pure frontend incident logic is isolated and imported directly by regression tests. All three request paths share the JSON transport helper; superseded browser requests are aborted, although an already-running upstream request may still complete.
- Combined text/media requests remain concurrent. Reused observations no longer construct an unused multipart body. Media observations remain visible without opening technical graph details.
- Local and Vercel static assets are checked for consistency by regression tests. No new external runtime dependencies or extra AI calls are introduced on the normal successful path.
- Run the existing test suites plus `tests/test_efficiency.py` and `tests/test_efficiency_frontend.cjs`. Reproduce component microbenchmarks with `python -m scripts.benchmark_efficiency`; it compares equivalent results and prints median timings. Live Gemini latency depends on the provider. Do not infer professional emergency validation from these software tests.
