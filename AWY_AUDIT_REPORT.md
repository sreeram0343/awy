# AWY — engineering and product audit
15 December 2026 · main @ 8030606 · [Implementation order](AWY_DEVELOPMENT_ROADMAP.md)

## Release decision

**Keep AWY in a supervised pilot with synthetic data.** It can search a pilot catalog, calculate financing, persist selected turns, queue dealership work and explain results conversationally. The most valuable differentiator is the connection between customer constraints, deterministic calculations and accountable human action. Today that connection depends on the wording of a question. In one live run the assistant offered a callback without opening a lead. Only an explicit human request produced a task. In a fresh conversation it invented prior budget context.

**Voice is blocked.** Two independent paths reached ElevenLabs and returned no audio. Restore quota and verify the intended speaker before changing providers or prompts. Separately, gate customer records and paid operations before exposing the pilot. No evidence supports selling this as continuously learning, full-duplex or ready for unattended dealership use.

## Scope and method

The clean nested repository awy was the only main checkout with the recent microphone work and local configuration. The sibling development branch was six commits ahead and 37 behind its origin/main with uncommitted work. The recovery branch ended at 36c3bc3. Neither was merged or treated as shipping code. The outer runtime-audit folder supplied Playwright tooling only. No previous results were counted. Sources included Git history, tracked app, frontend, data and tests, Alembic, README, docs inventory, CI and deployment definitions. This is a risk-based review, not a line-by-line certification. References below are relative to this revision.

Recent progression from 8fd5169 through 1ee2bf6, 8739e2f, 59e04bf and dd76801 addressed voice routing, custom voice, playback and verification. 57a5f6e and 8030606 changed recording, transcription and reconnection. The public product copy and README describe the target more broadly than the observed behavior.

### Execution evidence

|Check|Observation and boundary|
|---|---|
|Environment|Existing sibling Python venv and frontend node_modules. Next 16.4.6, React 19.3, TypeScript, Tailwind, FastAPI, async SQLAlchemy, Pydantic settings, LangGraph, google-genai, HTTPX, FastEmbed, BM25 and Qdrant. No package changes. Backend reads repository .env via app/core/config.py:47. Development SQLite and a remote vector URL were configured.|
|Isolation|Fresh SQLite, Alembic through 0005, app.db.init_db two-record seed, isolated local vector path with remote settings cleared, Uvicorn 127.0.0.1 port 8115 and Next dev port 3000 with NEXT_PUBLIC_API_URL pointing at it. Real configured providers, synthetic prompts only. No writes to existing customer DB or cloud vector index. Read-only counts in awy_dev.db were 22 vehicles, 27 variants, 80 reviews and 22 inventory rows. The smaller seed limits conclusions about recall.|
|API|GET /api/v1/health, /vehicles and /openapi.json each returned 200. OpenAPI contained 64 paths. Eight POST /voice/text calls returned 200 including the speech failure. Inspect provider_status independently of HTTP status.|
|Browser|Headless Chrome loaded /, /assistant, vehicles and finance deep links and /staff with 200. No uncaught page exception or error console event captured in that route sweep. Next logged missing sizes and LCP hints for the Nexon image. Document width was 390 at a 390 × 844 viewport on all five checks. This does not establish keyboard, touch or screen-reader accessibility.|
|Network|Vehicles returned 200 repeatedly, including three reads on the catalog visit. Finance triggered successful on-road-price and EMI requests. Staff showed credential entry. No staff token was issued. Denied or unavailable microphone produced a visible error. A suggested car prompt then returned a real Nexon card and transcript over WebSocket.|
|Quality checks|ESLint 0 errors, 7 warnings. Local tsc --noEmit produced no diagnostics. Initial next build could not reach Google fonts. Two network-enabled retries failed in globals.css processing when the Turbopack Node worker exited with code 0 before connection. Dev worked. Host-specific cause unresolved. npm audit reported 8 transitive findings, cross-spawn critical and seven moderate across minimatch and TypeScript ESLint packages. Deployment reachability and Python advisories remain unverified.|
|Test prerequisites|An empty unmigrated run showed an early failure. tests/test_endpoints_extended.py:39 bypasses the isolated client fixture. With migrations alone and offline model mode, 107 passed and 4 failed in 17.69 s. Hybrid benchmark and semantic retrieval lacked the collection, spec lookup lacked vehicles, repeat ingestion inserted 80 instead of zero. These are prerequisite-sensitive results. See seeded rerun below.|

The sandbox denied local sockets. Network-enabled checks were repeated outside it. Live credentials were present for GEMINI_API_KEY, ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID. ELEVENLABS_MODEL_ID resolved to eleven_multilingual_v2 and GEMINI_MODEL to gemini-2.5-flash. ELEVENLABS_AGENT_ID is separate from the TTS speaker. No missing key was established. Other deployment inputs include DATABASE_URL, QDRANT_URL, QDRANT_API_KEY, QDRANT_LOCAL_PATH, SECRET_KEY, APP_ENV, ENVIRONMENT, ALLOWED_ORIGINS and the public API origin. Do not place credentials in frontend variables.

## Existing architecture

```mermaid
flowchart LR
  Home["Public /"] --> C["/assistant"]
  Home --> D["/staff"]
  C -->|REST and WebSocket| API["FastAPI /api/v1"]
  D -->|Bearer REST| API
  API --> F["Finance and CRM services"]
  API --> V["Voice controller"]
  API --> G["LangGraph and typed registry"]
  V --> G
  V --> K["VehicleKnowledge and Gemini"]
  V --> E["ElevenLabs HTTP TTS"]
  API --> H["Hybrid search"]
  H --> B["BM25 and Qdrant"]
  F --> SQL[(SQL)]
  G --> SQL
  K --> SQL
  I["Pilot JSON ingestion"] --> SQL
  I -->|FastEmbed| B
```

Router inventory at app/api/v1/router.py:15 covers health and metrics, vehicles, search, calculate, leads, voice, agents, memory, operations, ownership and complaints. Staff credentials are issued by script, hashed and checked for expiry and role at app/core/staff.py:16–48. Customer UUIDs follow a different trust model. Production Compose specifies PostgreSQL, Qdrant, migration then two Uvicorn workers, and separate Next frontend. Same-origin production calls need external routing including WebSocket upgrade or a correctly baked public origin. No production proxy, Docker, Postgres or restore test was executed.

### Existing agent execution

```mermaid
flowchart TD
  T["Voice text or final transcript"] --> R{"Endpoint keyword gate"}
  R -->|other| K["VehicleKnowledge and local or Gemini reasoning"]
  R -->|matched| S["Append user turn and load SQL checkpoint"]
  A["POST /agents/turn"] --> S
  S --> P["Supervisor extracts requirements and classifies"]
  P --> N["One domain node"]
  N --> X["Registry validates permissions, schema and applicable approvals"]
  X --> H["Verification and handoff"]
  H --> D["Persist draft, run and state"]
  D -->|voice path| L["Optional Gemini rewrite"]
  D -->|direct agent| O["Return result"]
  L --> O
  K --> O
```

This is bounded agentic software. The supervisor routes discovery, knowledge, finance, lead, scheduling, advocacy, ownership and resolution work. The graph has a single specialist pass plus verification, with real database tools and approval records. There is no evidence of open-ended planning or independent collaborating models. The model can improve phrasing but the registry controls side effects. Adding more agents would increase the number of paths to reconcile.

The two keyword lists at endpoints/voice.py:58 and agents/graph.py:99 disagree. SQL checkpoints preserve requirements, selected vehicles and intent. The voice rewrite sees up to four recent entries and up to four selected vehicles, with a twelve-entry history cap (voice_service.py:232–283). Its prompt includes the user query, intent, authoritative draft and vehicle facts. Gemini failure can return the draft. The SQL output is written before rewriting. No final structured check reconciles prose with action receipts. Input validation and tool permissions reduce risk, but instruction-like text and model-generated claims still need regression tests. No live adversarial testing was performed.

The hybrid service combines filtered dense and sparse retrieval with weighted rank fusion (hybrid_search_service.py:19,149–240). Ingestion chunks reviews and embeds them. The exercised discovery route used search_vehicles and relational data. A separate search API does not demonstrate review-grounded answers. Treat specifications, dated prices, dealer stock and owner opinions separately. Feedback, evaluation, draft generation and manager review exist at operations.py:39,165,435,528. These are useful governance primitives. No measured improvement, deployed policy version, automatic promotion or rollback was demonstrated.

### Existing voice pipeline

```mermaid
flowchart LR
  M["Microphone permission"] --> W["PCM WAV utterance"]
  W --> P["POST /voice/transcribe"]
  P --> G["Gemini speech to text"]
  M -. alternate recognition .-> B["Browser speech recognition"]
  B --> T["Final text"]
  G --> T
  T --> S["WebSocket or HTTP text"]
  S --> A["Automotive turn and optional text rewrite"]
  A --> D["Transcript and cards"]
  A -->|unmuted| E["ElevenLabs voice ID and model ID"]
  E -->|MP3| U["Base64 then browser playback"]
  E -->|failure| F["Text and provider status"]
```

**Confirmed failure chain.** Direct service synthesis of “Hello” returned quota_exceeded, zero bytes in 1,215 ms. The HTTP journey logged ElevenLabs 401 quota_exceeded in 4,308 ms. Chrome received state_change, tool_executed, memory_updated, vehicle_cards, agent_transcript, audio_unavailable with quota_exceeded and final state_change. A separate voice lookup returned 401. No conclusion about voice gender, identity, account entitlement after quota recovery or model compatibility follows from that lookup.

The service trims the selected ID and sends it in the URL, passes model_id in JSON, waits up to 14 seconds and accepts nonempty audio/mpeg on 200 (elevenlabs_service.py:79–116). Normal turns use server defaults. The standalone TTS route permits overrides. Signed agent sessions and tokens are distinct from this path. No direct Gemini speech output was found. voiceAudio.ts:143 cancels browser speech. Commit 59e04bf removed SpeechSynthesisUtterance playback. Earlier builds could use a browser voice. Reproducing the historical report needs the affected build, selected settings, provider event and audio from that session. Attributing it to Gemini would be speculative.

Capture and playback use getUserMedia, PCM encoding, AudioContext and HTML audio (voiceAudio.ts:92–195,238–365). The WebSocket audio_chunk message carries a finished transcript. Speech is buffered by utterance. The UI can interrupt and cancel work, resume capture after 300 ms and show connection loss (AutomotiveAssistant.tsx:426–440,540–557,784–808). A timer alone does not guarantee session recovery. Physical input, Malayalam recognition, acoustic echo, interruption during playback, reconnect across workers, naturalness and time to first audible sample remain unverified.

### Existing customer data

```mermaid
flowchart TD
  Browser["Local saved cars, history and customer ID"] --> API["Customer APIs"]
  API --> C["Customers, preferences and consent"]
  API --> G["Conversations, messages and checkpoints"]
  G --> R["Agent runs, tool records and audit logs"]
  API --> L["Leads, appointments and follow-ups"]
  API --> O["Owned vehicles, service and complaints"]
  Staff["Staff credential and dealership"] --> L
  Staff --> O
  R --> Q["Feedback, evaluation and improvement proposals"]
```

## Live customer journey

One anonymous session, then a new ID. Only the greeting requested audio. Timings are single client wall-clock observations including local overhead, not percentiles.

|Input or intent|Observed outcome|Assessment|
|---|---|---|
|Hello · 7.45 s|Welcomed the buyer and asked how to help. No audio.|Useful text, failed voice.|
|Safe automatic family car below ₹12 lakh in Kochi · 1.60 s|No match. Asked whether budget or transmission could change.|Appropriate for the two seeded records. No unsupported automatic offered.|
|Compare those two · 1.68 s|Asked for two models.|Correct clarification after zero results. No successful two-car comparison established here.|
|Too expensive, what about mileage · 2.95 s|Asked which model, listing Nexon and Classic 350.|Avoided inventing mileage but offered a motorcycle in a family-car context.|
|Buying this month, please call me · 1.05 s|Asked for phone and offered immediate contact. Tool trace was gemini_grounded_reasoning.|No lead or callback receipt. Asking for contact is reasonable. Timing promise unsupported.|
|I want a human advisor · 1.53 s|request_human_handoff ran and one pending internal task existed.|Queue write verified. No contact, named owner or delivered summary verified.|
|What was my budget · 1.53 s|Ran discovery and repeated no match.|Failed to answer the explicit recall question.|
|Same question with fresh ID · 2.21 s|Claimed prior chat about ₹11 lakh Nexon and ₹2.25 lakh Classic 350.|False continuity. This does not establish a cross-customer data leak.|

Immediately after those eight calls, read-only SQL counts showed two conversations, ten messages, five runs, four tool records, one task, zero leads, customers or appointments. Five graph turns explain the ten stored messages. Browser testing separately produced a manual Nexon at ₹11 lakh with 17.44 km/l from the pilot fixture. Product accuracy outside the supplied data was not established. No real dealership contact was attempted.

### Seeded rerun and decisive counterexamples

On another disposable pair, ran Alembic head, scripts/ingest_data.py and python -m pytest tests -q --tb=short with remote Qdrant cleared and HF_HUB_OFFLINE=1. Ingestion created 20 vehicles, 21 variants, 51 prices, 80 reviews and 80 vectors. **111 passed, one Qdrant server-version warning, 15.75 s.** Earlier stalled runs were stopped. tests/conftest.py:4 clears provider credentials. The suite verifies local contracts, including finance, permissions, persistence, lifecycle, tools, retrieval and voice handling. It cannot validate paid audio or generated wording.

A separate six-turn ASGI run against that ingested DB with live Gemini and synthesis disabled returned six HTTP 200s.

1. The same automatic family request produced Tiago EV at ₹10.15 lakh. Changing constraints to manual acceptable under ₹15 lakh produced Punch at ₹8.35 lakh and Nexon at ₹11.15 lakh. The small seed explains the earlier lack of options.
2. “Compare Tata Nexon vs Tata Punch” returned two Nexon cards and said Punch was unavailable. This contradicted the immediately preceding results.
3. “What was my budget?” produced ₹8.35–11.15 lakh, the prices of the shortlist, instead of the ₹15 lakh ceiling.
4. “Calculate EMI for Nexon with 2 lakh down payment for 5 years at 9 percent” produced approximately ₹22,357 at 9%. The actual Nexon tool record used 9.5%, ₹1,276,620.43 on-road and ₹22,611.03 EMI. A standard 60-payment reducing-balance check at the requested 9% gives about ₹22,349. The graph also calculated Punch despite the explicit target. The mismatch is between request, tool inputs and generated answer. The calculation engine passed its unit tests.
5. A next-week test drive invoked availability and requested name, phone, date, time and consent. No booking was asserted. Conflict resolution and subsequent delivery were not exercised live.

## Project health

Judgment on a 0–10 production-readiness scale. Zero means absent, five means supervised pilot, ten requires operational evidence.

|Area|Score|Basis|
|---|---:|---|
|Frontend|6|Three working routes, broken local production build|
|Backend|6|Typed endpoints and transactions, inconsistent turn entry points|
|AI intelligence|4|Useful constraints, false recall and comparisons|
|Agentic architecture|6|Real tools and checkpoints, competing dispatch rules|
|Voice agent|2|Transcript succeeds, required speech unavailable|
|Database|6|Five migrations and seeded persistence, incomplete deletion boundary|
|Security|3|Scoped staff access, weak customer identity and spend controls|
|Performance|4|Single-turn waits up to 7.45 s observed, no load evidence|
|User experience|5|Useful cards and error states, misleading promises|
|Code quality|5|Typed modules, duplicate catalog and speech paths, seven warnings|
|Testing|7|111 seeded passes, live counterexamples outside suite|
|Production readiness|2|Build, privacy, finance and speech release blockers|
|Commercial viability|4|Useful dealership workflows, no measured conversion or cost baseline|

## Issue register

P0 blocks release, P1 required for MVP, P2 important improvement, P3 later. S means roughly 1–2 engineering days, M 3–5, L 6–10, XL more than 10. Estimates exclude external approvals. C denotes observed or directly evident behavior. R denotes a risk inferred from code. Paths starting endpoints/ are under app/api/v1/, other backend paths under app/, UI under frontend/components/ unless specified.

|Issue|Severity|File and line|Evidence|Root cause|Technical and business impact|Recommended fix and acceptance|Priority / size|
|---|---|---|---|---|---|---|---|
|01 Customer ownership R|Critical|endpoints/memory.py:123,183,198 and ownership.py:92,120 and agents.py:40|Identifiers supplied by caller, no customer principal in these signatures|Trust placed in IDs and client consent|Private records and tenant boundaries at risk|Bind signed sessions to dealer and verified owner. Two customer and two dealer isolation tests cover reads, writes, exports and erasure|P0 L|
|02 Paid service exposure R|Critical|endpoints/voice.py:147,253,262,292,410 and schemas/voice.py:72|Public verification, session, synthesis and socket paths. Standalone text lacks cap|No visible shared quota or actor budget|Spend and availability risk|Restrict diagnostics and token issuance, bound requests and concurrency. Over-limit calls incur no provider work|P0 M|
|03 No speech C|Critical|services/elevenlabs_service.py:79–132 and services/voice_service.py:138–154|401 quota_exceeded, zero bytes, browser audio_unavailable|Provider quota rejected synthesis. Metadata 401 unresolved|Silent voice experience loses primary product value|Restore entitlement, verify configured ID and model, decode audio and obtain speaker sign-off. Keep visible text failure on quota errors|P0 S plus provider|
|04 Finance divergence C|Critical|agents/graph.py:281–304 and services/voice_service.py:245–283|9% became 9.5%, generated amount differed from stored result|Fixed rate and KL, stale shortlist, free-text rewrite|Inconsistent estimates undermine purchases and auditability|Parse or confirm all assumptions. Render numbers directly from one tool receipt. Exact 9% case must agree across UI, transcript, audio and SQL|P0 M|
|05 Production build C|High|frontend/next.config.ts:5–14 and frontend/app/layout.tsx:2–12|Font fetch failure then two CSS worker failures|External fonts and unresolved worker startup in this environment|Cannot certify deployable bundle|Reproduce in clean CI and supported Windows environment. Pin build inputs and require successful build plus start smoke test|P0 M|
|06 Dependency findings C|High|frontend/package-lock.json:1 and requirements.txt:1–20|npm flagged critical transitive cross-spawn and seven moderate. Python uses lower bounds|Unverified dependency closure|Build supply chain and repeatability risk|Trace dependency parents, patch and lock. Scan runtime and build separately. No unresolved critical finding without documented disposition|P0 M|
|07 Comparison contradiction C|High|services/vehicle_knowledge.py:202–232,384–390 and agents/graph.py:239–260|Punch present then denied, two Nexon cards|Variant matches sliced before distinct model resolution. Graph can favor prior pair|Wrong shortlist and lost buyer confidence|Resolve explicit names before pronouns, one variant per requested model. Both orders and EV versus petrol fixtures pass|P1 M|
|08 False recall C|High|agents/graph.py:99–125 and agents/checkpointer.py:24–34|Budget query ran search in both sessions|Keyword search conflates recall and discovery|Invented memory and weak personalization|Read attributed constraints, distinguish unknown from inferred. Return ₹15 lakh after revision and ask fresh users for budget|P1 M|
|09 Split conversation C|High|endpoints/voice.py:58–125 and agents/graph.py:862–878|Five runs for eight turns, draft differs from spoken answer|Parallel dispatch and storage before rewrite|Incomplete histories and unreliable support records|One turn contract and final delivered-message log. Every accepted turn has one ID, outcome and exact delivered text|P1 L|
|10 Callback without receipt C|High|endpoints/voice.py:58 and tools/registry.py:503–519 and endpoints/operations.py:302–340|Zero leads after purchase intent. Internal tasks can be marked completed by processor|Callback wording bypasses graph. Task processing conflates queue and resolution|Missed leads and false customer expectations|Collect consent, summary and contact. Require owner acknowledgement. Repeat request yields one task and no delivery claim before evidence|P1 M|
|11 Stale or synthetic inventory R|High|VehicleCatalogView.tsx:60–78 and services/vehicle_knowledge.py:172–182|Six-record fallback, prior in-memory snapshot retained on empty query|Multiple unmanaged sources|Unavailable models can appear verified|Use scoped SQL truth, explicit stale and unavailable states. Empty tenant and outage tests never return fixture cards|P1 M|
|12 Retention gaps R|High|services/memory_service.py:265–293 and frontend/app/assistant/page.tsx:96,157–181|Deletes preferences and linked messages only. Browser retains up to 60 entries|No unified lifecycle for checkpoints, runs and browser data|Sensitive text may outlive user expectations|Define purpose, TTL and erasure scope. Verify deletion or justified retention across each store and browser|P0 L|
|13 Voice continuity R|High|services/voice_service.py:50–95 and endpoints/voice.py:411–454,470–505|Process sessions, 30-minute receive timeout, complete utterances and buffered MP3|Worker-local state and serial calls|Restarts can lose context, long waits and interrupt races|Persist minimal turn state, enforce deduplication, test disconnect and interrupt on two workers. No stale audio or repeated write|P1 L|
|14 Test fixtures C|Medium|tests/conftest.py:4–44 and tests/test_endpoints_extended.py:39 and scripts/ingest_data.py:15|107/111 without ingestion, 111/111 after|Suite depends on pre-existing data outside fixtures|False failures and local contamination risk|Dedicated isolated integration bootstrap. Fresh run twice yields same result, never uses developer DB|P1 M|
|15 Operational visibility R|Medium|core/observability.py:10–36 and endpoints/health.py:21–48|Local counters by raw path, no per-turn spend proof|No distributed provider accounting|Unclear outage and margin drivers, high-cardinality identifiers|Aggregate route templates, redact details, track model usage, TTS units, latency and outcomes. Reconcile sampled turns to invoices|P1 M|
|16 Accessibility and navigation R|Medium|VehicleDetailsModal.tsx:64–70 and VehicleComparisonView.tsx:25–27 and AutomotiveAssistant.tsx:201|Plain overlay divs, unused language and EMI props, effect warning|Incomplete keyboard and component contracts|Potential lost focus, difficult transition to finance|Test keyboard entry, Escape, trapped and restored focus, language and selected variant continuity at phone width|P2 M|
|17 Unverified learning R|Medium|endpoints/operations.py:435–558 and frontend/app/layout.tsx:18|Proposal review exists, user-facing self-improvement claim|No demonstrated release and evaluation loop|Regressions or overstatement|Version proposals, compare held-out cases, require signed approval and rollback. No change from feedback alone|P3 L|

## Product surface review

- **Public** — the landing page links workflows, voice, dealership, privacy, catalog, staff and finance. Keep one prominent buyer entry and a secondary staff path. Qualify self-improvement and availability claims.
- **Assistant** — Sidebar, TopHeader, CommandPalette, HelpModal and AwyIcons support navigation. AutomotiveAssistant and VoiceSettingsModal mix buyer actions with provider diagnostics. Keep mute, retry, microphone check and human help. Move privileged tests and provider detail to staff. The replay control was visible after unavailable audio. Verify its behavior before treating it as working.
- **Shopping** — VehicleCatalogView, VehicleCard, VehicleDetailsModal and VehicleComparisonView should share one selected variant and provenance. FinanceCalculator produced live API calls. Preserve the calculation engine. Remove duplicate requests, hardcoded failure inventory and misleading verification labels. Compare and finance callback props flagged by lint are wiring risks, not proof every button is broken.
- **Commitment** — CustomerTestDrivesView and TestDriveModal offer overlapping request surfaces. Share validation and distinguish requested, confirmed and cancelled. Keep MyVehiclesView and OwnershipSupportView available to existing users, defer expanding them. History, settings and CustomerPrivacyView need one consistent clear, export and retention explanation.
- **Staff** — StaffPortal.tsx:547–560 spans overview, customers, leads, inventory, appointments, service, complaints, follow-ups, intelligence, evaluation, analytics and administration. AnalyticsView and VehicleAdminModal belong behind staff controls. Prioritize pending handoffs and appointments. Consolidate overlapping evaluation views. Session storage holds the bearer credential at StaffPortal.tsx:244. Prefer short-lived revocable sessions. Authenticated UI actions, actual external delivery and every modal were not live-tested.

## Recommended future architecture

```mermaid
flowchart LR
  U["Customer text and voice"] --> P["Session, dealer, consent and quota checks"]
  U --> STT["Speech recognition"] --> P
  P --> T["Single turn coordinator"]
  T --> M["Scoped SQL state and consent"]
  T --> K["Catalog, stock and sourced reviews"]
  T --> F["Deterministic finance"]
  T --> W["Lead and appointment transactions"]
  W --> Q["Durable outbox and staff queue"]
  Q --> D["Assigned adviser and receipts"]
  T --> V["Check facts, numbers and actions"]
  V --> R["Persist delivered reply"]
  R --> UI["Text and cards"]
  R --> E["ElevenLabs audio and cancellation"]
  R --> O["Redacted quality, latency and cost"]
  O --> H["Offline evaluation and approved versions"]
```

Retain the existing stack. Start with one dealership, one reviewed dataset, one language verified on devices and one accountable staff queue. The roadmap contains the full feature classification, acceptance gates and implementation order. Open decisions include authorized speaker identity, quota and region, inventory owner and freshness SLA, permitted retention, contact channel, staff response hours, and pilot cost ceiling. No live provider token totals, unit costs, commercial conversion estimates or external regulatory conclusions were available.
