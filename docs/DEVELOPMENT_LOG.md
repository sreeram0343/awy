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
