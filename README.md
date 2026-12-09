# LifeBridge AI — From Chaos to Verified Action

> **Hackathon prototype | Text-first | India | Deployment: Vercel (pending)**
> Not a substitute for emergency responders or professional medical advice. In an emergency, contact 112 directly; do not wait for AI analysis.

LifeBridge AI is a stateless, pan-India emergency and disaster decision-support web application built for the **PromptWars × Macbease** challenge (**"From Chaos to Action: The Gemini Life Bridge"**). It converts unstructured, informal, incomplete, and multilingual real-world incident reports into structured situational assessments and **action checklists screened by deterministic rules against a curated knowledge base** — while remaining usable through India's **112** emergency helpline and a **Gemini-free manual fallback mode** even if AI services fail or disconnect.

---

## 1. Official Challenge Alignment

- **Challenge:** From Chaos to Action: The Gemini Life Bridge
- **Chosen Vertical (Provisional):** **Emergency and Disaster Response** (`emergency_and_disaster_response`, configurable in [`modules/incident_categories.json`](modules/incident_categories.json)). *Note: Because the official competition vertical list was not supplied in the workspace brief, this vertical is flagged as provisional in the configuration, API responses, and UI pending confirmation before final submission.*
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
5. **Next Best Questions:** Non-blocking safety-focused clarifications, with a reminder not to delay contacting emergency services.
6. **Resilience During AI Outages & Brief Disconnections:** Provides always-accessible click-to-call **112** (`tel:112`), immediate pre-Gemini safety screening, and a zero-AI **Manual Emergency Fallback** backed by preloaded curated pan-India guidance.

---

## 3. Implemented vs. Planned Features

### Implemented (Current Prototype)
- Unstructured text analysis (`POST /api/v1/analyze`) supporting English, Hindi (Devanagari), and Hinglish.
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
- Public Vercel deployment and end-to-end production testing.
- Optional voice and image input modalities; not implemented in the text-only prototype.
- Additional regional Indian language packs beyond English, Hindi, and Hinglish.

---

## 4. Architecture & Application Workflow

```text
User Input (Text or Manual Category)
  ├──► [Always Visible] National 112 Panel + Static Emergency Notice
  │
  ├──► Input Validation (bytes <= 32KB, chars <= 5000, UTF-8, 12-digit ID redaction)
  ├──► Immediate Safety Screen (minimization contradictions, temporality, hazard cues)
  ├──► Gemini Structured Extraction (one logical request with bounded retries, untrusted delimiters, Pydantic schema)
  │        └── On API failure/outage ──► Safe Degraded Response + Safety Screen + Manual Fallback
  ├──► Domain Router (config-driven multi-hazard normalization & out-of-vertical check)
  ├──► 14-Stage Deterministic Verifier (evidence matching, phone sanitization, location scope,
  │                                     prerequisites, hazard conflicts, source expiry check)
  ├──► Action Generator (priority-sorted approved checklist, clarifications, limitations)
  └──► Accessible Frontend Rendering (textContent, risk/evidence graphs, checklist, questions)
```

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

### 14-Stage Deterministic Verification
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

The source records carry review and expiry metadata. These fields are internal knowledge-base metadata, not external certification. Source-to-action mappings and precise supporting passages still require independent review.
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
pip-audit -r requirements.txt
```

### Observed Results (9 December 2026)
- **Latest full Pytest run:** 63 passed, 1 failed. The only failure was the optional live Gemini integration test, with `[Errno 11001] getaddrinfo failed` during DNS resolution. All network-independent tests passed.
- **Live Gemini:** The optional integration test passed earlier; the updated dashboard also rendered a successful live Gemini response for a fictional Hinglish flood report. Local connectivity was intermittent.
- **Prior static checks:** Ruff passed, Bandit reported zero issues, and pip-audit reported no known vulnerabilities at the time of those runs. These checks do not constitute a security certification. Repeat on the final revision.
- **Gitleaks v8.30.1:** Staged changes scanned with exit code 0 and no leaks found before this README revision. Repeat before committing. Ignored virtual environment files are not part of the staged scan.
- **Repository preflight:** 37 tracked files, approximately 0.354 MB before this documentation revision; one local/remote-tracking branch (`main`).
- **Deployment and accessibility:** Production smoke tests and automated accessibility audits remain pending.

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

**Deployment status:** Prepared locally; public deployment and production verification pending.

The Flask app exports `app = create_app()` from root `app.py`. Vercel can detect Flask and run it as a Python function. `.python-version` specifies Python 3.12; `vercel.json` configures function duration and required data/template inclusion. `public/static/` contains copies of the original local static assets.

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

**Deployed URL:** Pending successful deployment and smoke testing.

---

## 10. Assumptions & Known Limitations

- **Provisional Vertical:** Emergency and Disaster Response is assumed pending official vertical confirmation.
- **No Real-World Fact Verification:** Evidence matching verifies quotes against the user's submitted text; LifeBridge AI cannot verify whether a reported event occurred in reality.
- **No Automated Dispatch:** Clicking checklist items or submitting a report never contacts 112 or emergency services automatically; users must initiate calls via `tel:112` or dial directly.
- **Instance-Local Rate Limiting:** In-memory sliding-window throttling is instance-local, not a global rate limit. Serverless scaling can bypass per-instance limits; public abuse and API quota exhaustion remain risks. Hosting and Gemini usage are subject to provider limits and potential charges.
- **Limited Offline Resilience:** First-time page access and Gemini AI analysis require internet connectivity; only previously loaded 112 contact info and baseline manual fallback guidance remain usable during temporary disconnections.
- **Verification scope:** A matched quote is not proof of a correct interpretation, and internal source mappings do not guarantee clinical or emergency applicability. This prototype needs independent expert review before real-world emergency use.
- **Unexecuted checks:** Vercel production verification and automated axe-core/Lighthouse browser audits remain pending.
- **Input scope:** Text only; voice, photos, video and live feeds are not implemented.
- **Privacy:** Avoid submitting real personal or medical details in demonstrations. Gemini processes submitted report text; redaction is limited and does not guarantee anonymization.
