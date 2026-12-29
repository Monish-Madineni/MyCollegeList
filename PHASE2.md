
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
