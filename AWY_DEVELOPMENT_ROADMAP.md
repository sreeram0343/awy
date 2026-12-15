# AWY — prioritized development roadmap
15 December 2026 · baseline 8030606 · [Audit and evidence](AWY_AUDIT_REPORT.md)

## Decision and scope

**Next engineering task — establish a server-verified customer and dealership session boundary.** The same identity must govern memory, voice, tools, exports and staff handoffs. Today several routes accept caller-provided IDs. Building richer memory before enforcing ownership would increase the amount of data exposed to an authorization mistake. Start with anonymous, dealer-scoped, short-lived sessions and require verified ownership before linking existing records. Do not require registration to browse.

At the same time, the account owner can restore ElevenLabs quota and confirm the approved voice. That is the fastest operational unblock. A paid audio check must pass before voice sign-off. Until the finance invariant is fixed, withhold generated repayment figures from any public pilot.

**MVP outcome** — a buyer states budget, use and constraints by voice, receives a defensible shortlist, compares distinct variants, sees an indicative calculation, and requests an adviser or test drive. Staff receives a consented summary and the buyer sees its actual status. A returning verified buyer can correct or forget prior preferences. Start with one dealer, reviewed Kerala pilot data and staffed hours. Validate English first and gate advertised Malayalam support on equivalent tests. Preserve existing ownership and complaint capabilities.

## Feature gap analysis

P0 release blocker, P1 MVP, P2 important after the core journey, P3 defer. Effort is relative to the current code. S 1–2, M 3–5, L 6–10 and XL more than 10 engineering days. Rows describe distinct capabilities so a verified subcomponent does not imply an entire workflow works.

|Feature|Current status|Required improvement and dependency|Business value|Priority / effort|
|---|---|---|---|---|
|Seeded migrations and ingestion|Fully implemented and verified|Preserve SQLite CI fixture, add Postgres parity|Repeatable pilot|P1 S|
|Catalog and finance HTTP reads|Fully implemented and verified|Keep response tests and dated rules|Reliable building blocks|P1 S|
|Customer authentication and tenant ownership|Not implemented for verified customer boundary|Server identity, record checks, verified linking|Protect customer trust|P0 L|
|Staff credentials and roles|Partially implemented|Preserve digest, expiry and manager checks, add revocation and UI tests|Accountability|P0 M|
|Configured spoken output|Implemented but broken|Resolve quota, verify approved ID, real MP3 playback|Core product unavailable without it|P0 S|
|Microphone to Gemini STT and Malayalam quality|Unable to verify|Physical device and noisy-room evaluations with consent|Voice accessibility|P1 M|
|Responsive voice and interruptions|Partially implemented|Utterance timing, cancellation, resume and bounded retries after entitlement|Fewer abandoned calls|P1 L|
|Conversational finance|Implemented but broken|Bind requested terms and model to authoritative result|Avoid misleading estimates|P0 M|
|Discovery and recommendations|Partially implemented|Explicit hard constraints, rank preferences, ask one useful question|Relevant choices|P1 M|
|Named comparison|Implemented but broken|Distinct requested IDs and variant clarification|Defensible trade-offs|P1 M|
|Intent and objection handling|Partially implemented|One turn router, budget recall, follow-up and negation fixtures|Fewer lost prospects|P1 L|
|Persistent customer memory|Partially implemented|Consent-aware cross-session read, correction and erasure after authentication|Continuity without false claims|P1 L|
|Automotive knowledge retrieval|Partially implemented|Connect evaluated review snippets to claims, cite date and source|Trust in recommendations|P1 M for specs, P2 L for reviews|
|Inventory integration|Partially implemented|Reviewed dealer import and freshness first, live DMS connector later|Avoid unavailable offers|P1 M|
|Failure inventory|Placeholder or mock implementation|Remove hardcoded substitutes outside explicit demo|Avoid false verification|P1 S|
|Lead qualification and summary|Partially implemented|Budget, use, timing, contact permission, unresolved objections and source turn|Actionable leads|P1 M|
|Human escalation|Partially implemented|Assign owner, acknowledgement and customer-visible outcome|Reliable follow-through|P1 M|
|Test-drive scheduling|Partially implemented|One request flow, concurrency and confirmation receipts|Dealership visits|P1 M|
|Internal follow-ups|Partially implemented|Due date, owner, completion evidence, retry policy|Reduce missed callbacks|P1 M|
|Personalized external delivery|Not implemented|One opted-in channel after approved templates, outbox and opt-out|Return engagement|P2 L|
|External CRM sync|Not implemented|Only after a pilot names a CRM and duplicate handling contract|Reduce re-entry|P3 XL|
|Sentiment intelligence|Not implemented as validated scoring|Start with explicit dissatisfaction and human escalation. Require labeled bilingual evidence before scoring|Uncertain incremental benefit|P3 L|
|Ownership, service and complaints|Partially implemented|Retain lifecycle tests, verify dealer service data before expansion|Retention|P2 L|
|Feedback collection|Partially implemented|Link ratings to final answer, version and resolution|Find repeat defects|P2 M|
|Controlled improvement|Partially implemented|Offline comparisons, review, rollout and rollback|Measured quality gains|P3 L|
|Conversation analytics|Partially implemented|Track outcome and correction by journey, redact content|Prioritize fixes|P2 M|
|Usage and cost monitoring|Partially implemented|Add Gemini usage, TTS consumption and spend limits to request timing|Protect margins|P0 M for caps, P1 M for reconciliation|
|Dealership management|Partially implemented|Tenant tests and credential lifecycle first, postpone self-service onboarding|Safe expansion|P2 L|
|Overlapping booking forms, diagnostic controls and alternate turn logic|Unnecessary or redundant|Share forms and turn service, restrict diagnostics, remove unused SDK only after import and build checks|Lower maintenance|P2 M|
|Production deployment|Unable to verify|Resolve local build, proxy, TLS, database recovery and worker behavior|Reliable releases|P0 M for build, P1 L for operations|

## Ten tasks in implementation order

|Order|Deliverable|Completion test|
|---:|---|---|
|1|Bind customer and dealer identity across REST, WebSocket and tools. Add consent and retention policy.|Guest browsing works. Unrelated owners and dealers cannot access records. Erasure covers linked stores.|
|2|Gate provider operations and instrument spend. Restore quota and run a short controlled ElevenLabs canary.|Restricted diagnostics, enforceable limits, expected voice and model, decoded audio and visible quota failure.|
|3|Make clean installs, CI fixtures and production build repeatable. Resolve critical dependency finding.|Fresh migration, ingestion, 111 baseline tests plus new cases, lint, type check, production start and route smoke pass.|
|4|Fix finance before generated amounts are exposed. Require explicit terms and approved rule version.|Nexon-only 9% case uses 60 months and ₹2 lakh down, with consistent numbers in every output.|
|5|Consolidate routing, action receipts and persisted final replies across text and voice.|Every synthetic turn has one trace and exact final message. No action guarantee without matching status.|
|6|Implement explicit recall, consented profile updates and unknown-state handling.|Revised ₹15 lakh ceiling survives authorized return. Fresh session reports no known ceiling.|
|7|Unify catalog truth, selection and comparison. Remove silent demo inventory.|Tiago EV discovery and Punch versus Nexon succeed in the pilot fixture. Empty catalog shows unavailable.|
|8|Complete voice capture, cancellation, playback and worker recovery against the shared turn path.|Device matrix passes correct speaker, mic denial, interruptions, disconnect and no duplicate actions.|
|9|Connect purchase intent to consented lead, assigned handoff, test-drive request and internal follow-up.|Staff sees a concise summary, buyer sees pending then confirmed status, retries create one request.|
|10|Rehearse a supervised pilot with rollback, cost and quality thresholds.|Pass safety, privacy, finance, recovery and voice gates, then obtain dealer sign-off for staffed operation.|

## Six stages and exit gates

Ranges are planning estimates for two experienced engineers with part-time QA and dealer support. They are not measured throughput. Allow roughly **6–10 weeks to a supervised MVP** through stages 1–4 with overlapping QA and prompt provider access. Stage 5 gates unattended launch. Account delays, integration contracts and data cleanup can extend this.

### 1 · Stabilization · XL · 1–2 weeks

- **Work and components** — Tasks 1–4. Extend core/staff patterns with customer sessions and scoped repositories. Verify REST, WebSocket and memory boundaries, restrict diagnostics and rate-limit expensive calls. Check ElevenLabs quota and approved speaker. Fix graph finance inputs and protect numeric outputs. Reproduce Next CSS worker failure on a clean runner, review lockfile and pin Python dependencies. Separate CI fixtures from development stores.
- **Dependencies** — Approved account access, dealer identity rules, financial fixture and clean CI runner.
- **Exit** — All P0 findings have passing evidence or the affected surface remains closed. Repeat deployment build and migrations without touching real data. Customer isolation matrix passes. Provider outage returns usable text and accurate status.
- **Outcome** — A safe, repeatable internal environment with trustworthy calculations.

### 2 · Core AI intelligence · XL · 2–3 weeks

- **Work and components** — Tasks 5–7. Use one orchestrator for endpoints/agents and endpoints/voice. Keep LangGraph and registry. Store intent, requested constraints, explicit versus inferred facts, chosen IDs, source versions and final response. Enforce schema-checked tool inputs. Preserve numeric facts and action state after rewriting. Use SQL for inventory and specifications. Use reviews only for attributed experience claims after retrieval evaluation.
- **Dependencies** — Verified identity, finance fixtures, catalog owner and stable variant IDs.
- **Exit** — Replay both audit journeys, no-match, ambiguous models, revised constraints, unsupported facts, fresh sessions and consent withdrawal. Require zero invented memories, unsupported actions, altered monetary values or hard-filter violations in the release suite.
- **Outcome** — Consistent shopping guidance across channels. No additional specialist agent required.

### 3 · Voice agent completion · L–XL · 1–2 weeks

- **Work and components** — Task 8. Instrument voiceAudio, AutomotiveAssistant, voice endpoints and provider services from end of speech through STT, model, tools, first audio and playback. Keep ElevenLabs as sole output provider. Add cancellation IDs, bounded reconnect, turn reconciliation and no automatic replay of side effects. Consider streaming only if measured waits justify it.
- **Dependencies** — Working entitlement, speaker reference, shared turn state, target browser devices and consenting bilingual testers.
- **Exit** — Test desktop Chrome, Android Chrome and iOS Safari, quiet and noisy conditions, permission refusal, silence, quota, timeout, interruption and worker change. Proposed pilot targets are p95 end-of-speech to first audio under 4 seconds and p95 stop-to-silence under 300 ms over at least 50 successful measured turns per supported language. Report failure rate separately. Obtain human speaker and intelligibility approval.
- **Outcome** — A measurable voice experience with honest text recovery.

### 4 · Functional MVP · XL · 2–3 weeks

- **Work and components** — Tasks 9–10. Connect CRMService, follow-up tasks, appointment transitions, StaffPortal and customer history. Ask for timing and preferred contact only when useful. Show summary for correction. Include budget, constraints, shortlist, objections, consent, next action and owner. Give staff a queue ordered by due time. Preserve manual confirmation.
- **Dependencies** — Staff roster and response hours, actual availability, approved inventory freshness window and data-handling agreement.
- **Exit** — Run buyer-to-adviser and return journeys with two staff users. Confirm one slot cannot be confirmed twice. No contact on declined consent. Queue completion requires evidence. Pilot owner reviews missed requests, corrections, response time, confirmed visits and spend per qualified lead.
- **Outcome** — One dealership can operate the entire assisted purchase loop without a new dashboard or external CRM.

### 5 · Production readiness · XL · 2–4 additional weeks

- **Work and components** — Exercise Compose and CI against PostgreSQL and Qdrant, two workers, HTTPS and WebSocket proxy. Verify secret rotation, restricted logs, alerting, queue recovery, backup restore and rollback. Measure concurrency, provider failures and cost per completed conversation. Add keyboard and screen-reader checks. Reconcile retention across SQL, browser, traces and backups.
- **Dependencies** — Pilot traffic assumptions, agreed latency and spend thresholds, retention owners and rollback authority.
- **Exit** — Restore into a clean environment, replay an interrupted transaction once, pass multi-tenant regression tests and sustain agreed peak load without duplicate writes. Reconcile provider usage to billing. On-call owner signs off on incident drill.
- **Outcome** — Repeatable, monitored deployment with bounded costs and recovery evidence.

### 6 · Commercial expansion · incremental L–XL per integration

- **Work and components** — Add a single external delivery channel or CRM adapter only when pilot evidence shows missed follow-ups or duplicate work. Use consent checks, durable outbox, provider receipts and deduplication. Add onboarding and reporting by dealership. Review redacted failures, create versioned prompt or policy proposals, compare against held-out English and Malayalam cases, require manager approval, canary and rollback.
- **Dependencies** — A named paying partner, provider contract, measurable baseline and sufficient reviewed feedback.
- **Exit** — New integration improves an agreed outcome without worsening privacy, factual accuracy, cost ceiling or duplicate rate. Revert a policy version in rehearsal. No production self-editing from raw feedback.
- **Outcome** — Expand only proven workflows. Defer predictive sentiment, autonomous outreach, extra agents, broad ownership expansion and decorative analytics until measured need.

## Release evidence to keep

For each release retain revision, dependency lock, migration level, catalog and financial-rule versions, provider model and approved speaker reference, test corpus, exception count, redacted action receipts, device results, observed latency distributions, sampled spend and rollback owner. Track verified facts separately from proposed targets. Never store credentials or customer audio in release notes.
