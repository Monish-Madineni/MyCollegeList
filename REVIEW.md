# MyCollegeList release review

Branch `polish/counselling-experience` starts at `3cf54c2`. The review is local. The public homepage returned HTTP 200 and both deployed static files matched the original Git revision after line-ending normalization. Signed-in review used disposable local accounts. No production data, credentials, service settings or historical ranks were edited. The pre-existing untracked Node setup files stayed out of the change.

## Priorities and implementation

1. Establish a baseline, protect accounts and verify the admissions snapshot.
2. Fix search coverage, navigation, rank comparisons and the path from results to preferences.
3. Make shared controls, community pages and mobile layouts consistent in both themes.
4. Verify search order, privacy, accessibility and deployment readiness.

| Area | Implementation and findings |
| --- | --- |
| Global navigation | `templates/base.html`, `static/site.css` and `static/site.js` share tokens, focus indicators, a sticky search bar, mobile navigation, accessible suggestion selection, request cancellation, loading and failure feedback. Removed the blocking external font request. Preserved the favicon and local theme preference. |
| Home | `templates/home.html` keeps the hero, links the three student tasks and reads counts from the directory and branch data. |
| Finder and range browser | `main.py`, `templates/smartsearch.html`, `templates/search.html` and shared `templates/cutoffs.html`. Fixes missing branch choices, invalid category lookup, lost search state and unbounded HTML output. GET searches retain filters, sorting, page and rank in the URL. Old form POSTs redirect. Never share a results link containing private search terms. Mobile filters collapse after a search. |
| College | `templates/college.html` opens and highlights the searched branch and category, links back to results, distinguishes missing values and labels Final fees. Result plus buttons lead to the college save controls. Preferences still represent colleges. |
| Community | `discussions.py` and `templates/discussions.html` retain public reads, sign-in prompts, nested replies, New/Top/Active and one vote per account and target. Improved parent links, score feedback, labels, target sizing, validation and prompts. No reporting queue or moderator workflow was found. Plan reporting, spam controls, moderator review and an appeal path separately. |
| Accounts and lists | `student_accounts.py`, `counselling.py`, `templates/profile.html` and `templates/counselling.html`. More visible My lists, activity counts, clearer privacy language, removal confirmation and first/last navigation. Existing numeric moves, up/down controls, ownership checks, row locking and unique college constraints stay in place. |
| Discovery and trust | `main.py`, `templates/about.html` and `templates/error.html`. Added canonical links, Open Graph, a public sitemap, robots rules, private noindex, HTML errors, source limitations, privacy and the public repository for feedback. An approved private support address is still needed. |

## Data integrity

The checked-in SQLite snapshot has 159 colleges and 46 branches. Valid records require nonempty institution and branch codes. The join count is before individual category, rank, branch and seat filters.

| Table | Valid | Directory matches | Unmatched rows | Missing rank cells across 18 columns |
| --- | ---: | ---: | ---: | ---: |
| Phase 1, 2025 | 942 | 907 | 35 | 810 |
| Phase 2, 2025 | 960 | 920 | 40 | 801 |
| Final, year unconfirmed | 961 | 961 | 0 | 828 |

- Phase 1 also contains six non-data rows. No duplicate valid institution/branch keys or zero closing ranks were found. All 1,902 early-phase rows matched the two supplied CSV exports across the 18 rank fields after treating blanks and NA as null. The files say SC-I. No independent official verification or workbook-based corrections were attempted.
- Unmatched Phase 1 codes are ANUG, ESUT, ESUTSF, JNTHM T, JNTSSF, KUEWS F, MGUNS F, PUCE, SKEC and SUCE. Phase 2 also has AURC, AURH, AURK and GKEM. Obtain the corresponding official directories before mapping codes. No aliases were guessed.
- ETM, CSI and MMT were absent from the old selector and CIC was duplicated. Options now come from distinct database codes. Fees are absent in the early tables. Final has fees for all records, with branch differences at JNTH, JNTM, JNTS, KUWL and OUCE. Verify the Final source, year and current fees before making stronger claims.
- Historical closing ranks do not guarantee admission. Update the snapshot assertions and About coverage figures when importing a verified new release.

## Verification

No tracked tests existed. In a fresh environment install `requirements.txt` plus `httpx` for FastAPI TestClient, then run `python -m unittest discover -s tests -v` from the root. The suite forces an isolated temporary SQLite account store before importing the app. Do not import the app first with production variables.

- Nine tests passed in `tests/test_platform.py`. Coverage includes snapshot parity, fee differences, rank ordering across phases, validation, search paging, SEO, safe errors, signed-in lists, duplicates, ownership, CSRF, escaped posts, replies, vote idempotence and logout. OAuth checks use mocked Google requests and token verification, covering state, replay, PKCE parameters, nonce rejection, secure cookies, redirect restrictions and expiry.
- Rank 15,000, CSE, OC, Boys, Final returned 120 results across six pages, including five lower ranks. Default order remains ascending. Nearest is opt-in.
- Headless Chrome exercised 320, 375, 430, 768, 1024 and 1440 pixels in both themes. No page overflow was detected. Tested lookup keyboard controls, branch search, paging, return links, contextual saving, create/rename/reorder/remove/delete, posting, nested replies, voting, sorting and profile activity. Rechecked mobile and desktop after query optimization. Node syntax and Git whitespace checks passed.
- axe-core reported zero violations for selected WCAG A/AA rules across ten views at 375 and 1440 in both themes. This is not certification. Follow up with screen readers, iOS Safari, Android, live Google consent and PostgreSQL staging. The before captures blocked external font requests. The gallery is a separate review artifact and includes isolated QA activity only.
- No production writes, live student credentials or real OAuth tokens were used. Google consent, Neon concurrency and real-device performance remain unverified in this release.

## Performance and operations

Static assets use versioned URLs and one-hour caching. Account and query HTML is private with no-store. Directory and branch caches hold immutable admissions data only. Restart after changing the snapshot. Queries select just the requested rank and visible fields. Sorting and pagination still operate on matching rows in memory, reasonable for this snapshot. Consider SQL pagination as the dataset grows.

The directory primary key and composite college/branch keys cover college lookup. Discussion college, reply question and list owner indexes already exist. Consider account activity indexes if measured traffic warrants them. No indexes or schema migrations were applied. Removed SQL debug logging and automatic creation of empty admissions tables.

The free Oregon Render service had automatic deployment off. Three log intervals from the Uvicorn launch command to startup completion measured roughly 18–20 seconds. A public homepage request took about 0.76 seconds. Local isolated import with SQLite took about 2.5 seconds in one run. These measure different things. Hosting wake-up before command launch, Python imports and Neon connection/schema setup need separate instrumentation to attribute full cold-start latency. No hosting changes made.

## Release and rollback

1. Review `git diff 3cf54c2...HEAD` on the branch and run the test suite. Confirm the target repository. The local origin still uses the older My-First-Project URL.
2. After approval push the branch to [MyCollegeList](https://github.com/Monish-Madineni/MyCollegeList), open a pull request into main, and merge after review. Record the prior live Render deploy ID and commit.
3. Confirm the existing Neon and Google environment settings are present without copying secrets. No new variables or migrations are required. In Render open college-rank-app and manually deploy the reviewed main commit.
4. Check the homepage, robots, sitemap, a college, the sample rank search, return navigation and a public thread. Use a dedicated approved test account for Google consent and private list actions. Monitor application errors. Avoid seeding public activity.
5. If checks fail, roll back to the recorded prior successful Render deploy. Revert the change on main through a reviewed pull request before redeploying. No data rollback is needed for this patch.
