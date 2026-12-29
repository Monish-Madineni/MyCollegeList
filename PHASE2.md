
## Restore verified 2025 coverage and preserve discussion return context

Official TG EAPCET sources are linked on /about. Run python admissions_import.py to check admissions.db. To rebuild, install pypdf and run python admissions_import.py PDF_DIRECTORY NEW.db using the three named PDFs. Review new hashes and counts before switching files. database.db stays unchanged. Only the new SQLite snapshot has additional directory entries and SC-II/III fields. Legacy SC maps to SC-I only on 2025 screens. The 2025 PDFs contain no fees.

Phase 1 went from 907/942 to 942/942, Phase 2 from 920/960 to 960/960. All 18 shared values per row matched. Added verified Final 2025 (951/951). Null rank cells across 22 columns are 990, 979 and 968 respectively. No duplicate keys. 174 directory entries. Preserved split codes JNTHM T, KUEWS F and MGUNS F as stored. Added missing codes instead of merging institutions across years. GLWC uses the 2025 campus field for those phases. Older Final remains 961/961, 828 missing cells, year and historical fee validity unconfirmed. No mapping from unsplit SC to subgroups. Return links accept only internal result routes with reconstructed queries.

## Compare up to four colleges

catalog.py caches only read-only public records by phase. Comparison selections persist in session storage. Public link omits personal rank.

## Apply optional institution and historical fee filters before rank selection

District, place, type, campus, affiliation and fee bounds combine before the five closest lower ranks. Fee ranges are available only for undated fees. Branch, category, year and phase stay in the main filters.

## Add private ordered branch plans alongside existing lists

New branch_plans and branch_entries tables reference the account and plan. No existing list rows migrate. A plan key is college plus branch. All changes lock the parent and rebuild its ordered rows atomically in one batch, with stale choice checks. Plan entries keep the selected phase, category and seat group. They do not submit options.

## Export owned lists as PDF CSV or print views

Install updated requirements including ReportLab. /export/{kind}/{id}/{format} always resolves the authenticated owner. Shortlist exports leave branch-dependent values blank with dashes. No public links or persistent files.

## Chart verified closing ranks across counselling phases

Numeric meters and text compare three 2025 phases. Older fees and unsplit SC are not plotted as a second year. Extend FILES, TOTALS, table registry and category mappings only after a second official year is reviewed.

## Add reporting and role-gated reversible moderation

MCL_MODERATORS is a comma-separated list of administrator-approved internal account IDs, empty by default. Reports and posting share an eight-per-minute account limit and normalized duplicate check. Hidden posts are excluded from feeds, threads and profiles. Hidden replies retain a placeholder to keep their descendants readable. moderation_events records decisions and actor IDs. Audit access should be restricted. Configure staff before inviting reports.

## Add a sourced counselling updates page

announcements.json is a curated, versioned list of year, title, details and source. Require review of the TG EAPCET document before adding dates. Incomplete records and unofficial URLs are excluded. No notification infrastructure or paid services.

## Validate migrations and streamline storage startup

## Architecture and validation

FastAPI serves Jinja templates and the existing small JavaScript bundle. SQLModel reads the new admissions.db snapshot. catalog.py caches public directory and phase lookups for comparisons and plans. It never caches sessions, full URLs or private lists. The supplied database.db is the original, unchanged input and rollback copy. admissions_import.py uses pypdf only at import time. The source table stores file identifiers and SHA-256 digests. Run the importer into a new file and compare before changing the app snapshot. The verified 2025 rebuild reproduced all snapshot rows. A branch-code grouping check found no conflicting trimmed branch names across the three 2025 statements.

The existing numeric Final option 3 stays attached to the undated archive to preserve old links. Option 4 selects official Final 2025. Early phase IDs 1 and 2 retain their meaning. Direct college lookups for new institutions default to a phase with records. The same SC key selects unsplit SC in the archive and explicitly labeled SC-I for 2025. For later imports verify the official format, add a unique year/phase ID and table, update the catalog, model, totals and chart registry, and test all category mappings before enabling cross-year trends. The 2025 parser is purpose-built, not a general PDF importer.

### Test evidence

Run from the repository root in a clean environment. Install requirements.txt and httpx, then run python -m unittest discover -s tests -v, python admissions_import.py, node --check static/site.js and git diff --check. Use a fresh process because importing main initializes storage. Never use production credentials for QA. The suite sets a temporary SQLite path and disables DATABASE_URL before importing the application.

21 tests cover source consistency, rank selection, pagination, filter combinations, comparison bounds and share URL, missing data, internal returns, posting and voting, authentication with mocked Google, CSRF, ownership, duplicate entries, order changes, schema replay, exports, trends, moderation and announcement validation. Local headless Chrome at 375, 768 and 1440 pixels in light and dark themes checked layouts and interactions. The separate gallery contains sample captures. This is not a screen-reader audit, physical-device test or live Google login.

An isolated PostgreSQL cluster ran the previous revision against an empty database and created a synthetic user and shortlist. The new release initialized twice, retained the old shortlist and passed branch plan create/add/move, CSV export, question/reply, report and moderator removal checks. No real Neon or user records were used. The isolated database was disposed of after testing.

### Performance

Paired local FastAPI TestClient run against a Git archive of 0b144fd and the reviewed code. Clean Python process and isolated SQLite per revision, dummy OAuth settings, one warmup plus 20 requests for each endpoint. Observed medians in milliseconds follow.

| Endpoint | Baseline | Phase 2 |
| --- | ---: | ---: |
| Home | 19.08 | 22.68 |
| Rank 15000 CSE | 44.68 | 51.90 |
| AARM | 31.24 | 38.72 |

Single process import was 7171 ms before and 8050 ms after. These timings include local machine variability. The new controls and HTML add overhead. Profile rendering and query plans again with production-like concurrency. Public facet options are escaped and cached, result links reuse the return URL, verified tables have branch indexes, and preference writes batch entries. Full matching rows are still sorted and paged in memory.

Previous Render logs showed about 18–20 seconds from command launch to startup completion, excluding time before launch. The service previously opened three PostgreSQL connections for schema setup. The new initializer uses a single connection and transaction for all five components. Check event=storage_ready and hosting timestamps separately after a staging deploy. No plan change and no claim of a measured hosted speedup.

### Security and migration checklist

1. Review the branch against 0b144fd. Preserve the existing untracked Node setup files. Before modifying persistent production storage, record the live Render deploy and Git revision. Obtain an encrypted PostgreSQL backup with pg_dump in custom format using the approved secret mechanism and verify restoration to an isolated database. Verify Neon recovery availability. No production backup or migration was run in this local-only review.
2. Use an isolated staging database. The additive schema runs at application startup under the existing PostgreSQL advisory lock. New tables are branch_plans, branch_entries, flags, hidden_content, moderation_events and posting_limits. Existing account, shortlist, vote and discussion records stay in place. No new branch rows are inferred from college-only choices. Verify stable IDs and counts before and after a repeated initialization.
3. Use approved moderators only. Never accept client-provided roles. Server-side session and CSRF validation protect private edits, reports and moderator actions. Existing ownership checks are independent of moderator privileges. Reports are not public. No self-service role elevation. The duplicate window is per account, not per network. It does not prevent coordinated abuse. Review report retention, staff coverage and escalation policy before public rollout.
4. Install updated dependencies on staging, configure the approved moderator allowlist, validate real Google sign-in, exports, existing lists, hidden content and connection timing. Use only intentional synthetic actions in staging. Verify no new secrets, raw content or personal ranks enter logs. The dedicated comparison share link omits rank. Address-bar URLs can contain rank and search state. Advise students to use the shareable link.
5. After approval push the branch, review and merge into GitHub main, then manually deploy that commit on Render. Verify homepage, new institutions, example rank, discussions, update page and authorized account flows. Check errors, SQL latency and startup logs.
6. If checks fail, restrict discussion access first. Earlier code does not honor hidden_content and could republish removed posts. Roll back the service to the recorded deployment only after mitigating that risk. Preserve additive tables for recovery. Old code will not display new plans or added institutions. Prefer a forward fix for visibility problems. Restore the backup only for confirmed corruption after reconciling newer writes.

### Known limits

No confirmed year for legacy ranks or tuition. The official 2025 statements do not establish current fees or a second year for annual trends. Original directory names, location and establishment fields can predate the selected year. Additional identifiers have no invented establishment dates. Unknown ranks never become zero in comparisons. There are no published deadline guesses or automatic notifications. PDF uses standard fonts and neutral headings. Print and CSV are available for names outside basic Latin coverage. No staging or production deploy was performed.
