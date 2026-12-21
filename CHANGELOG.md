# Changelog

Entries before v0.6.28 are in the git history of this file (complete up to v0.6.30) and in the GitHub releases.

## v0.6.28 - 2026-11-17 - optional Rebound sub-skill (Frontier)

- Frontier: an explicit VP path (command line, then `FRONTIER_VP_DIR`, even when defined empty) that is missing or invalid now makes setup and VP-dependent commands refuse with exit 2 instead of falling back to a configured or neighbouring VP. The test package installs a safety net (`frontier/tests/sandbox.py`) that blocks Python-level sockets and unregistered program launches; it is not a sandbox. Known limit: native calls are outside its guarantees, and in a filtered run a denial swallowed in `tearDownClass` or `tearDownModule` is not checked. Run the suite in a container without network for real isolation.
- Rebound: each neighbouring idea is criticised alone in a separate context (two objections, one proposed change) after the prior-art searches and before any ranking, then the author may rewrite its statement (`frontier/tools/rebound.py pack | record --critique | repair --repair`). A missing critique is marked `[REB-CRITIQUE]` without blocking; an invalid repair blocks with `[REB-REPAIR]`. The number of critiques is capped by `rebound_critiques_max` in `frontier/config.json`, a rewritten statement by floor(length x 1.25 + 60) characters, and a same-family critic is disclosed. Judged by models only (ideas kept more often after critique and rewrite, novelty unchanged): an aid, not a measured claim.
- Rebound: optional handoff to `frontier/SKILL.md` on explicit request only, with a bilingual opening disclaimer from `frontier/tools/disclaimer.py` on the first physical line; model-judged proposals and test plans are not a measured claim. Cards may include executed test results. Checks reject a leading blank line, spaces or a BOM; same-family tournament comparisons are disclosed in the report.
- Rebound scope: tried on empirical ideas only (finance, medicine, distributed systems, education); `SKILL.md` says not to use it on legal questions.

## v0.6.29 - 2026-11-18 - English public names, bibliography addresses

- Public English names: `tools/read_possibles.py` → `tools/read_candidates.py`, `frontier/tools/tournoi.py` → `frontier/tools/tournament.py`, `frontier/schemas/tournoi.json` → `tournament.json`, `tools/sources/justice_administrative.py` → `administrative_justice.py` (`search_justice_administrative` → `search_administrative_justice`), and `tests/test_check_verif_fixes.py` → `test_check_verification_fixes.py`. Temporary transition scripts remain at `tools/read_possibles.py` and `frontier/tools/tournoi.py`: each prints one `deprecated path, use …` line on stderr and executes the current script with the same arguments and exit status. Remove these transitions in a later release; update installed briefs and commands. Schema and source-module paths are breaking changes. The corresponding test modules use `read_candidates` and `tournament`.
- Input aliases, with a one-line `deprecated name, use …` warning on stderr: gateway command `search-justice-administrative` → `search-administrative-justice`; plugin `engines`/`access` engine `justice-administrative` → `administrative-justice`; configuration `possibles` → `candidate_reading` and `tournoi` → `tournament` (current key wins, with an explicit ignored-key warning when both exist). Output commands, journal pool/engine (`candidate_reading`/`read_candidates`) and messages use English names.
- Local catalogue columns: `note/annee/titre/methode/capacite/entree_sortie/resultat/verif/ampleur` → `relevance/year/title/method/capability/input_output/result/verification/scale`; grid columns and answer keys `donnees/transposable/autre_usage/forme/verifiable` → `data_availability/transferability/other_uses/form_score/verifiability`; effort `faible/moyen/fort` → `low/medium/high`; helper `forme_from` → `form_score_from`. Direction index fields `annee/liste/sujet` → `year/list/subject`. Complete and partial external tables, reordered or extended columns, old answer keys and effort values remain readable, with deprecation warnings. Mixed old/current headers are refused clearly. Only ingest/check require a complete 12- or 19-column header; successful ingest converts the complete table to English, preserving free text, comment positions and blank lines. Reading pads short rows and truncates extra cells; successful ingest writes that normalized content, so extra cells are lost on rewrite. Check reports inconsistent widths. Update reads identifiers without rewriting the table.
- Existing runs: read `tournoi_rebound.json` as `tournament_rebound.json`, and old `material.json` fields; all new writes use English names. `read_candidates.py --state STATE --show` reads saved `possibles.md/json` as `candidate_reading.md/json`, without fetching. If either `candidate_reading.md` or `candidate_reading.json` exists, the current pair is selected and both files are required; an incomplete current pair is refused even when the legacy pair is complete. Only when neither current file exists is `possibles.md/json` selected, again requiring both files. Generations are never mixed and legacy files are retained. For the tournament journal, an existing `tournament_rebound.json` takes precedence; `tournoi_rebound.json` is used only when the current path is absent. Tournament display mark `[TOURNOI]` becomes `[TOURNAMENT]`; cards with the old generated mark require regeneration. Repeats recognize legacy journal commands while preserving filters and pool limits. Batch receipts still do not classify candidates as read: the `read` filter remains the published behavior.

- Rebound cards without a requested debates tournament end with one line: "Ranking of the neighbouring ideas by debates is available on request (tournament)." It counts within the card limit and is omitted after tournament opt-in.
- Bibliography: at closure (`tools/finish_run.py`), a bibliography entry of `REPORT.md` receives the canonical public URL of its identifier (`tools/bibliography_links.py`, rules in `tools/config.json` `bibliography_links`: doi, pmid, arxiv, openreview, hal, nct and others). Only the shape the skill writes is handled: an unindented line `[n] ...` of the level-2 Bibliography section, on one physical line, carrying exactly one configured identifier that fully matches its rule. Anything else is left unchanged. `validate_card.py` warns `address not deducible`, without failing, when the entry carries a configured identifier whose address cannot be deduced: an entry continued on a next line, two identifiers on one line, a malformed or ambiguously punctuated identifier. An identifier in inline code or of an unknown family is ignored without a warning. The scanner is a line scanner, not a Markdown parser: it skips ordinary fenced code and HTML comments, but unusual Markdown (setext headings, raw `<pre>`/`<script>`, nested or indented fences, comment markers inside inline code) can shift what it takes for the section. URLs are deduced from syntax, not checked online; an equivalent URL already written with another spelling may get a second canonical URL once. One DOI period before a space or line end is detached (accepted risk: a DOI truly ending in a period loses it in the URL). HTML and data exports use the same decision. Older reports stay valid.

## v0.6.30 - 2026-11-18 - minimal repository

- The test suites (`tests/`, `frontier/tests/`) and their fixtures are no longer shipped: the repository keeps only what the skill needs to run, the documentation and one example. The suites are still run on the development tree before each release. No tool, prompt or behaviour changes.

## v0.6.31 - 2026-11-18 - strict minimum

- Removed the temporary transition scripts `tools/read_possibles.py` and `frontier/tools/tournoi.py` added in v0.6.29: use `tools/read_candidates.py` and `frontier/tools/tournament.py`. The input aliases (old command, engine, configuration keys, column names, saved state files) are unchanged.
- Removed the example run `examples/report-cs-ai/`; the capsule template and the local-documents source example stay.
- This changelog keeps v0.6.28 and later; a configuration note no longer names an internal run.

## v0.7.0 - 2026-12-07 - optional mechanism survey

- New optional mode, on explicit request only: `mechanisms/` surveys the reusable mechanisms of a topic, from open-source code first, then papers and talks, in twelve steps, and delivers them by fact class with checked excerpts (no ranks). Experimental.
- It reuses VP key resolution, the key broker and the start announcement; missing access, service locks and a computed Source coverage block are recorded and checked again at final assembly.
- Standard library only; existing VP modes are unchanged. Its tests are kept on the development tree, like the rest of the suite.

## v0.7.1 - 2026-12-07 - repair the first full mechanism survey

- 0.7.0's first full run exposed these defects despite its passing tests: broken literature harvest/merge, relay departures, brittle intake, numeric parsing, paper linkage, support transport and final assembly contracts.
- Reproduce imperfect replies and tool-to-tool command chains offline before repairs. Preserve raw replies, isolate bad rows, record partial receipts and keep truth checks strict.
- Prepare self-contained, adjustable checker batches with frozen repository trees/manifests; merge complete batch opinions. Read the host-declared checking family and report broker-held key names per work folder.
- Align English section titles and review columns with their templates; package step products and coverage records; support reopening an amended delivery, rechecking and closing against a new receipt. Clarify host handover, relay refusal, actual start times and checkpoints.
- Standard library only; truth thresholds and existing tests unchanged. Offline delivery trials pass; a new multi-hour survey and git-dependent checks remain unverified where git is unavailable.

## 0.7.2

- Restore the optional tracker pass (off by default), with English harvest/citation tools, explicit access skips, a short template and offline regression tests.

## v0.8.0 - 2026-12-12 - compact mechanism method and Gap Chase

- Make judgment briefs self-contained and capacity-bounded; bind Gap Chase originals to the session ledger, expose unverifiable order and provisional fidelity controls, and separate yield availability from threshold decisions. Budget amendments quote the registered person's words; orchestrator values remain declared, not measured.
- Gap Chase delivery starts with the complete root base plan, then mechanisms attached as reinforcements: laboratory measurement on one problem, one judge and three plans scored blind on 24 cases found this form improved target/reference/basics by 1.62×/1.46×/1.15×; a raw list improved the target 1.9× but reduced reference validation to 0.08 versus 0.27 without a list.
- Separate mechanism fidelity verification from utility scoring: both blind verification passes receive the entire retained source, and scoring rejects missing or stale proof. Positive controls cover all stated conditions; negative mutations change an attested value. Generate corrected views, delivery and counts with the existing judgment tool.
- Keep one mission ledger and deadline per mechanism session, including Gap Chase round shares. Ceiling changes require a recorded person's decision; child token notifications are summed separately from orchestrator values labelled declared, not measured. Check baseline timestamps against network attempts, and exclude unverified entries from useful yield.
- Share host pacing/stops across mechanism page and gateway routes, with per-attempt receipts. Accept literal/file passages and batch register checks; preserve failed retrieval receipts without claiming source support. These safeguards have offline regression coverage; real-course performance remains unmeasured.
- Replace the mechanism survey with the compact method: isolated memory, code/tests by family, source correction, double judgments and ranked results; retain focused offline tool regressions.
- Add optional Gap Chase: cited failure tree, private same-model baseline, one contestation call, neighbouring domains and double useful/absent screening. Later rounds share a smaller ceiling; defaults are unmeasured. One model suffices; Frontier's Rebound stays separate.
- Lab limits: 3.1× raw-passage matches per million tokens on one topic, two runs per method; both comparator runs stopped before full reading/proof, and one compact-method run had unreliable usefulness/absence screening. One problem yielded 15/35/37 useful additions. Passage presence is not semantic proof; product performance is unvalidated.
- Field limits: six single-model runs on the live web (one survey, five Gap Chase) drove these repairs; only the last completed the whole path (base plan first, cited gaps, whole-source double verification, scoring), with few rows proven and yield not established. Not yet measured: reliability with one model across topics, and whether Gap Chase adds value beyond a strong model's own plan.

## v0.8.1 - 2026-12-12 - Gap Chase delivers the base plan intact

- Gap Chase delivery now reproduces the captured root base plan verbatim in the body (fingerprint checked by `judgments.py render`), then lists proven reinforcements as short localized modifications (plan section, trigger, added control, decision on failure, at most 300 characters per field); evidence moves to an annex. In 0.8.0 the report could summarize the base plan, and plans written from it lost precise controls.
- Field evidence (laboratory, one model per run, other-family checks): on three problems, Gap Chase found mechanisms absent from a strong model's own pre-research plan (21 confirmed by an independent model, none refuted). On broad failure grids, giving the delivery to a planner did not improve plans; on cases targeting the researched gaps, it did (1.31× and 1.55×; short localized list with intact base plan 1.66×). Read Gap Chase as targeted reinforcement of a plan, not a general improvement. Six targeted cases and three plans per condition; not yet tested on a real project.

## v0.8.2 - 2026-12-21 - Access to research sources

- Bound abstract cleanup time and arXiv source sizes. Validate ustar checksums and accept only regular files and empty directories (POSIX and old GNU ustar), rejecting PAX and GNU extensions, links and devices before reading their payloads. Pin each full-text request and redirect to verified public IP addresses and ignore environment proxies.
- Preserve comparisons such as `p < 0.05` when cleaning HTML and XML abstracts and mark shortened DOI abstracts.
- Remove flattened list markers such as `C_LIO_LI` from bioRxiv and medRxiv abstracts.
- Bound preprint searches to 30 seconds across providers and report timeouts, outages and access barriers.
- Report the returned search count separately from the index total and reject unusable Europe PMC responses.
- Retry PubMed and OpenAlex HTTP 429 once after a bounded wait when allowed and report persistent limits even on fallback.
- Announce `CAP reached` on the last budgeted call and list refused requests per run and pool.
- Suggest an unquoted query on zero Europe PMC hits without running it automatically.
- Return normalized article bylines and compare shared authors with `independence <id> <id>`.
- Filter article searches with `--before YYYY` and rank by date or, where available, current citations.
- Page citing works with `--offset`, select Europe PMC or OpenCitations with `--via`, and show authors and reading status with `--table`.
- Report the first divergent character offset when `source.py check` refuses a passage.
- Show every verified fragment of each displayed FOUND claim in PRIOR-ART.md, including trailing qualifications.
- Fall back from Europe PMC XML to keyless PMC Open Data. Only the fallback checks the PMC retraction flag and limits XML downloads to CC BY or CC0 (135 of 195 articles in the comparison met the license filter). A bucket 403 can mean a missing object or denied access. Try the next version through .3 and record both routes on fallback.
- Search all Europe PMC preprints with `search-biorxiv`, keeping dates and withdrawal signals. Outside openRxiv, use Europe PMC dates even when Crossref has no record. If openRxiv version checks fail during an outage, report a provider error even for mixed results.
- Resolve PMID-only sources through PubMed for Crossref retraction checks and report unresolved checks as unknown.
- Distinguish outages from access barriers and missing pages. HTTP 402 and 451 now also lock the host in the mechanism survey. Use `source.py fetch --retry-outage` with a fresh destination after a timeout or HTTP 5xx.

## v0.8.3 - 2026-12-21 - arXiv source fallbacks

- Record unreadable arXiv sources in `meta.json` and try HTML then PDF for the same version. Policy refusals remain terminal.
- Skip large figures without copying their contents and accept tar archives ending on a block boundary with zero or one end block. Keep source and decompression limits.
- Keep HTML cleanup linear on malformed pages and report unreadable JSON metadata while continuing eligible full-text fallbacks. Record invalid publication dates and refused command-line identifiers in `meta.json`. Write `meta.json` atomically and keep the report writable when an identifier carries non-UTF-8 bytes, so a valid report is never truncated, treat out-of-range arXiv version dates as undatable, and bound version numbers instead of converting them.
