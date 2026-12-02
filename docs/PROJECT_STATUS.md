# AWY development status

**2 December 2026.** GitHub repository `sreeram0343/awy`, default branch `main`, audited at `c3999cc` with stabilization changes on `codex/stabilize`. AWY targets Indian automotive dealerships and English/Malayalam customer conversations. Its most mature vertical is retrieval over a pilot dataset. The next release gate is authenticated, dealership-scoped customer operations.

## Scope and structure

Earlier commits built the React workspace, CRM, finance, evaluation and voice UI. The latest upstream commit adds pilot ingestion, retrieval and finance engines. The original local checkout at `3707b15` also has uncommitted vehicle knowledge, ElevenLabs integration, tests, assets and a dashboard redesign. These are separate work in progress. Compare and reconcile them before merging changes to overlapping components. The earlier local audit predates the retrieval implementation.

| Directory | Responsibility |
| --- | --- |
| `frontend/app`, `frontend/components`, `frontend/public` | Next.js App Router, React 19, TypeScript, Tailwind, browser speech and workspace views |
| `app/api/v1`, `app/schemas` | FastAPI HTTP/WebSocket routes and Pydantic request/response contracts |
| `app/services`, `app/config` | Voice session rules, retrieval, indexing and versioned financial calculations |
| `app/core`, `app/db`, `app/models`, `alembic` | Settings, logging, async SQLAlchemy sessions, relational schema and migrations |
| `data`, `scripts` | Pilot source JSON and ingestion entry point |
| `tests`, `docs` | pytest, HTTPX ASGI and backend integration tests, design and delivery records |
| Repository root | Dockerfile, Compose, Python dependencies and example environment |

See [runtime architecture and target design](architecture.md) for the Mermaid diagram.

## Component assessment

| Component | Classification | Evidence and remaining gap |
| --- | --- | --- |
| Local pilot ingestion and storage | COMPLETED | Fresh SQLite and embedded Qdrant received 20 vehicles, 21 variants, 51 prices and 80 review vectors. Repeat ingestion passed duplicate checks. |
| Pilot retrieval | COMPLETED | FastEmbed BGE-small, SQL-backed BM25, hard filters and reciprocal rank fusion passed the 35-query service benchmark. Scope is the seeded corpus. |
| Finance backend | COMPLETED | Engine and HTTP tests cover configured pricing, insurance and reducing-balance EMI, including prepaid and near-zero-rate cases. Tests establish implementation behavior. Independent validation of rule accuracy and effective dates is outstanding. |
| Vehicle discovery UI/API | PARTIALLY IMPLEMENTED | List, filter and detail tests pass against a separate six-vehicle list. Voice has its own recommendation data. Ingested IDs, attributes and updates do not flow through these paths. |
| Conversational agent | PARTIALLY IMPLEMENTED | Typed EN/ML responses tested. Keyword routing and canned traces cover most offline intents. Optional synchronous Gemini call requires a key and separately installed SDK. Live provider behavior is UNVERIFIED. |
| Agent orchestration and consequential tools | NOT STARTED | No deployed supervisor graph, typed tool registry, approval ledger, dispatch worker or authenticated handoff. Trace labels can describe simulated actions. |
| Voice | PARTIALLY IMPLEMENTED | Session creation, WAV format, text fallback and WebSocket rejection of blank transcripts verified. Browser recognition/synthesis varies by device. Server cadence audio encodes tones. Microphone recognition, intelligibility and interruption on real devices remain UNVERIFIED. |
| Context, personalization and memory | PARTIALLY IMPLEMENTED | Session dictionaries and client-side panels retain transient preferences. Durable customer identity, opt-in history, deletion and cross-session personalization are NOT STARTED. |
| CRM, engagement and follow-up | PARTIALLY IMPLEMENTED | Lead/appointment endpoints use process lists even though a lead ORM model exists. A created appointment appears immediately in the list. Slot availability, durable booking, external delivery, retries and follow-up scheduling are missing. |
| Feedback and evaluation | REQUIRES IMPROVEMENT | Feedback endpoint accepts ratings. Service mixes seeded examples and fixed scores with process-local records. Retrieval benchmark runs real queries. No reviewed promotion process for agent changes. |
| Frontend delivery | PARTIALLY IMPLEMENTED | Patched clean install, type checking and production build pass. Page mounts voice, chat, agents, memory and integrations. Standalone dealership components alone do not prove a navigable end-to-end flow. Endpoints use localhost. |
| Frontend lint | BROKEN | 9 errors and 6 warnings across workspace components, including effect state updates, hook purity, declaration order and an untyped cast. |
| Staff identity and authorization | NOT STARTED | CRM reads, status updates, appointment lists and session routes lack principal/tenant checks. Lead dispatch collects consent but callers can supply dealership IDs. |
| Observability and resilience | REQUIRES IMPROVEMENT | Console logging and DB/vector health exist. Raw exception details can reach health callers, and a missing vector collection can still yield a healthy overall status. No request correlation, durable audit trail or verified recovery drill. |
| Production infrastructure | UNVERIFIED | Dockerfile, development Compose and Alembic exist. SQLite migration reached head. Docker daemon unavailable. PostgreSQL, remote Qdrant compatibility, CI release gates, backup restoration and multi-worker behavior need validation. |

## Security and operational risks

1. **Customer confidentiality and integrity.** CRM routes return contact details and accept writes without staff authentication. A process restart discards updates. A booking confirmation is emitted without a dealer reservation.
2. **Session ownership and resource limits.** Voice creates process-local sessions with no verified owner. Text/synthesis work and session growth lack application-level quotas. Add bounds, idle expiry, and identity checks before exposing provider-backed operations.
3. **Deployment defaults.** Credentialed wildcard CORS, example passwords, a default secret, published datastore ports and unconditional vector fallback are development settings. Require explicit deployment configuration. Use an explicit allowlist and fail readiness when required stores are unavailable.
4. **Dependency and data hygiene.** Next.js 16.4.0 triggered the build's security check. Patched production dependencies passed npm audit. Development dependency findings, Python dependency locking and image scanning remain open. The ingestion suite writes to configured stores. Isolate its credentials and fixtures in CI.
5. **Consistency and scale.** Ingestion writes vectors before final SQL commit. A failure can leave orphan points. BM25 is process-local, filtered sparse candidates are capped at one scroll page, and synchronous embeddings occupy the request loop. Exercise failure recovery, refresh and pagination before expanding the corpus.

## Completion estimate

**30% of ten equally weighted pilot acceptance gates are verified.** Award ten points only when an entire gate passes. These gates measure demonstrable capability rather than engineering effort. Passing gates are (1) clean local install/build, (2) repeatable pilot ingestion and retrieval, and (3) finance API calculations. Open gates are (4) tenant-scoped staff access, (5) durable CRM and approved tool execution, (6) consented cross-session context, (7) bilingual device-tested voice, (8) measured agent feedback and human review, (9) browser-tested customer-to-staff handoff, and (10) monitored deployment and recovery. The 85 passing tests primarily cover the first three gates. They do not establish readiness for real customer records.

## Recommended milestone

Implement tenant-scoped CRM access and durable transactions before adding autonomous follow-ups or production voice providers. Start with anonymous denial, staff membership, two-dealership isolation, and a restart test for one consented lead. [Prioritized roadmap](ROADMAP.md)
