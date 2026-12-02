# Development log

## 2 December 2026

Fetched upstream main at `c3999cc` into a separate worktree on `codex/stabilize`. Original local main has uncommitted dashboard, vehicle and voice changes. Integrate these by reviewing their diff against the current branch before merge.

| Check | Result |
| --- | --- |
| Fresh pilot ingestion | 20 vehicles, 21 variants, 51 prices, 80 reviews and 80 real vectors in SQLite and embedded Qdrant |
| Seeded backend suite | 85 passed with one warning during remote Qdrant probing. Includes API, database, finance, WS, semantic retrieval and repeat ingestion. |
| Warm service benchmark | 35/35 scenarios met the repository checks. One local run measured 22.41 ms p95. Machine and corpus size limit comparisons. |
| Migration | Fresh SQLite store reached `0001_initial_schema`. Fixed an out-of-scope SQLAlchemy reference in PostgreSQL bootstrap. Live PostgreSQL migration pending. |
| Frontend | Repaired missing transitive lockfile entries. Next.js 16.4.0 build raised a security error. Upgraded to 16.4.6. Clean npm install and production build passed. Production npm audit reported zero vulnerabilities. |
| Frontend lint | 9 errors and 6 warnings. Hook state updates, purity, declaration order and type cleanup remain. |
| Production integrations | Docker engine offline. Live Gemini, browser microphone, staff identity and dealer dispatch unverified. |

Fixed the fully prepaid EMI response contract, near-zero interest arithmetic and small-balance schedule rounding. A final voice chunk without a transcript now emits a recoverable protocol error. Removed user query text from the search timing log. The model download and pilot databases are local runtime artifacts.

To reproduce backend verification use the README setup in a fresh development directory, select SQLite, run ingestion, then run `python -m pytest -q` in the same environment. To verify the frontend run `npm ci`, `npm run lint` and `npm run build` from `frontend`. The build fetches fonts. For readiness, see [project status](PROJECT_STATUS.md) and [remaining milestones](ROADMAP.md).

## Recovery branch and staff CRM sprint

The clean clone of `sreeram0343/awy` fast-forwarded from `c3999cc` through six reviewed commits, preserving their SHAs. Both original worktrees were backed up locally. Their configured fetch and push URLs matched AWY. All six SHA lookups against the repository named in the unrelated demo responses returned no matching commit.

Recovered genuine catalog comparison, vehicle specifications and multi-turn references. Excluded simulated calendar/GitHub answers. Dashboard prototypes, catalog mutation endpoints lacking authorization, live provider credential brokering and unverified image assets remain in the local backup. Generated databases, installed packages, private environment files and the backup are outside the recovery commit set.

Resumed staff access work with an Alembic migration, personal credential issuance and revocation, role checks, dealership filtering and a staff sign-in page. The UI loads real CRM records and records appointments as requested. CRM data is still process-local. The client retains its credential in component memory and signing out clears it. API permissions are checked on every staff request.

Verification used a fresh SQLite migration through `0002_staff_credentials`, 20 seeded vehicles and 80 real vectors. Pytest passed 94 tests with one embedded-Qdrant connection-probe warning. Clean npm install, ESLint and the production build passed. Live PostgreSQL, provider-backed voice, and device/browser interaction remain unverified. Next milestone is durable consented leads and appointment requests.
