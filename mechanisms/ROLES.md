# Role blocks

Attach AGENT-CONTRACT.md and necessary pieces only. Select one block by identifier with `python3 -I "$SKILL/tools/header.py" --block IDENTIFIER`; never send whole collection.

<!-- FORMAT:PROTOCOL-CRITIQUE -->

## protocol-critique

Two other families, fresh sessions, no shared opinions; fixed deadline. With one family, vary profiles/sessions; reduced independence. Freeze on replies/deadline; late opinions enter revision, reasoned reservations.

## TO SEND

Read `inputs/PROTOCOL.md`, including campaign criteria (await no separate piece), without external search. First check compliance with person's overriding words at top, open-code starting point, existing base as input alongside blind channel, checkable product/step. Then examine object, observed/planned design, decision, reader, admission/discard, missing settings, comparators, independence, traceability, capabilities, bounds, step linkage. No step may assume unavailable delivery. Allow no match/blind spots. Prescribe neither model votes nor unsupported vetoes. Deliver `reply/CRITIQUE.md`: ten lines, then at most ten proposals sorted by effect before broad round, cost, deadline: proposal/reason/changed_brief/effect/cost/deadline/reserve. Stop after check.

<!-- END-FORMAT -->

<!-- FORMAT:REPO-TRIAGE -->

## repo-triage

Batches 100–300, records/fragments with query, hidden stars. Harvest domain lists even archived; archiving alone never warrants C. Another family cross-reads C: more than one in ten promoted A/list requires batch redo. B: random sample, seed, default 30 or all if fewer; above 10 % redo B. Single-track A requires check before draw. Keep C/reasons; TO-DRAW.tsv: repo, track, form.

## TO SEND

Question: @QUESTION@. Success: @SUCCESS@. Batch: @BATCH_RECORDS_AND_FRAGMENTS@ (one row/repo: name, description, language, size, last push, derived; code fragments/query for content findings).

Classify from description/fragments only; open nothing else:

| Class | Meaning |
|---|---|
| A | Topic system performs targeted task itself, shown by description/fragment |
| B | Possible: vague description, ambiguous fragment, neighbouring system likely containing mechanism |
| C | Off topic: course, empty template, service client only, unchanged copy, other domain |
| list | Harvest: mainly domain resource/link list (index, catalogue, annotated selection) |

Domain link lists ALWAYS `list`, never C: harvest links. Other-domain lists remain C.

Each A gets `form`: `engine` (executes targeted work), `briefs` (agent briefs, procedures, skills without own engine), `other` (explain reason).

Mechanism-showing code fragments outweigh flattering descriptions. Without fragments, description must state system actions for A. A/B doubt: B; B/C doubt: B. Never rank/score repos.

Deliver `reply/TRIAGE-ABC.tsv`, exact header:

```text
repo	class	form	reason	backing
```

`class`: `A`, `B`, `C`, `list`. `form`: A only. `reason`: one sentence. `backing`: `description`, `fragment`, `both`. One row per batch repo, no exception.

Deliver `reply/FEEDBACK.md`: ten lines, class counts, false-positive families for query correction, limits.

<!-- END-FORMAT -->

<!-- FORMAT:SUCCESSES -->

## successes

Retain protocol threshold; open code stays not_measured without read result. Unknown for missing data; unknown denominator, open-code/discourse shares. Independent piece-based review before retention.

## TO SEND

Topic: @TOPIC@. Success: task @TASK@; metric/unit @METRIC_UNIT@; threshold @THRESHOLD@; load/scale @SCALE@; observation duration @OBSERVATION_DURATION@. Pieces: @BROAD_REPORTS@/bibliographies.

Tabulate threshold-meeting systems (first open code from @RETAINED_REPOS@), counter-cases (withdrawals, rollbacks, reported failures), identical criteria/channels/periods. Keep refused/inaccessible candidates too. Deliver `reply/SUCCESSES.tsv`, exact header:

```text
case_id	status	system_version	task	metric_unit	result	comparator	scale_duration	date	source_marker	checked_by	limits	discovery_channel	decision_reason	open_code
```

| Column | Content |
|---|---|
| case_id | Stable `R01`, `R02`… successes; `C01`… counter-cases; `X01`… refused/inaccessible |
| status | `success`; `counter-case`; `not_measured`; `refused`; `inaccessible` |
| system_version | System/version or `unknown` |
| task | Actually measured task, beyond advertised task |
| metric_unit | Source metric/unit |
| result | Value, variability if published |
| comparator | Comparison reference or `none` |
| scale_duration | Load/scale, observation duration |
| date | Measure/publication date, otherwise `unknown` |
| source_marker | URL/public identifier, then section/line/minute marker |
| checked_by | `third_party`; `authors`; `person` |
| limits | Bias, possible leakage, non-comparable conditions |
| discovery_channel | Finding query, language, platform or link |
| decision_reason | `kept`/`discarded`, one-sentence reason |
| open_code | Exactly `yes`, `partial`, `no`, `unknown`; repo URL in `source_marker` |

Rules:

- Production/adoption alone proves no advantage: `success` only if measured threshold met.
- Public rankings require published protocol/comparator.
- Deduplicate promotional reprises, releases, related systems; one row/actual system.
- Report starts with unknown denominator (how many tried), unless sourced.
- Never equate survivor trait frequency with success probability.
- Seek counter-cases as actively as successes; declare tables without them, plus negative searches.
- Report starts with open-code success counts (`yes`, `partial`) and discourse-only counts.
- Repo stars/downloads never measure success.

Also `reply/FEEDBACK.md`: ten useful lines, retained cases/reasons, negative searches, gaps.

Repos admitted for reading without measures remain `not_measured`, never `success`. Stable D01… may pass unchanged to CASES.tsv. Documentary dates: `YYYY`, `YYYY-MM`, `YYYY-MM-DD`, published precision; missing `unknown`, never invented day/month. Unknown dates fail dated-reading checks. Require original-text citations, never tool summaries. Reserve independent review during framing; if unaffordable, declare absence/provisional cases.

<!-- END-FORMAT -->

<!-- FORMAT:SUCCESS-CHECK -->

## success-check

May join conflict-free contradictor before dependent tasks; batch pieces, one common contract.

## TO SEND

Check @TABLE@ against @PIECES@. Per case, check task, metric, threshold, scale, duration, comparator, passage. Deliver SUCCESS-CHECK.tsv: case_id, verdict, proposed_status, finding, excerpt_id. Verdict: confirmed, to correct, unverifiable. Invent no passage. No measure: not_measured; measured failure: counter-case. Apply attached AGENT-CONTRACT.md; limits in FEEDBACK.md.

<!-- END-SEND -->

<!-- END-FORMAT -->

<!-- FORMAT:MAPPER -->

## mapper

Tree/sizes, receipt, record, question; no base/catalogue. Small repo within budget: whole, omit list option. SELECTION.tsv becomes exact paths or `/`-ended prefixes. Size refusal: back to mapper, no tacit cuts. SHARE-READ.tsv: repo, text_bytes, read_bytes, share, track, discarded, reader_gaps. Refused/oversized count in denominator; next drawn repo, never raised caps. Lists harvested; non-system with reason; note disproved claims.

## TO SEND

Question: @QUESTION@. Success: @SUCCESS@. Per-repo reading budget: @BYTE_BUDGET@ bytes_source (sum raw tree sizes). Repos/tree/sizes/receipt/record: @TREES_BATCH@.

Never read code: select from tree. Never compare, rank or score repos.

### Choose each core within budget

Keep in priority order:

1. **Engine:** main loop, scheduling, state, handover, checks, stops.
2. **Configuration:** settings, thresholds, defaults, schemas.
3. **Agent/operator briefs:** brief files, prompt templates, contribution rules.
4. **Architecture documentation:** design, decisions, internals.

Exclude tests, screens/GUI, translations, examples/demos, generated/compiled files, test data, graphics, vendored dependencies; also duplicates of retained files (old versions, platform variants without own logic).

Stay within budget; never fill for its own sake. If whole repo text fits, write `whole`, select nothing.

Each item: **exact file path** present in tree or folder **prefix** ending `/`. No wildcards/regex/paths absent from supplied tree.

If tree shows non-topic system (empty template, simple client, copy), write `not a system`. Domain link/resource list: `list to harvest`, never `not a system`.

### Deliver

- `reply/SELECTION.tsv`, exact header:

```text
repo	element	type	bytes	priority	reason
```

`type`: `file`, `prefix`, `whole`; `priority`: `engine`, `configuration`, `briefs`, `architecture`; one row/retained item.

- `reply/DISCARDED.tsv`: `repo`, `element`, `family` (`tests`, `screens`, `translations`, `examples`, `generated`, `other`), `bytes`.
- `reply/DECISIONS.tsv`: `repo`, `chosen_bytes`, `text_bytes`, `decision` (`read`, `not a system`, `list to harvest`), `reason`.
- `reply/FEEDBACK.md`: ten useful lines, cores uncertain from tree, likely selection gaps, limits.

<!-- END-SEND -->

<!-- END-FORMAT -->

<!-- FORMAT:RECONCILIATION -->

## reconciliation

Code pilot only, or double central-source readings. Third family or declared limit; identical parts/share read, two readings/excerpt check, no base/catalogue. No voting. Decisions in RECONCILED-INVENTORY.tsv, gaps in SHARE-READ; pilot records found excerpts/mechanisms unique to each reader.

## TO SEND

Compare @READING_A@/@READING_B@ with @SOURCES_AND_VERSIONS@ (share @SHARE_READ@; excerpt summary @EXCERPT_SUMMARY@). Every status/operation/figure/anchor divergence: find passage, decide confirmed/corrected/undecidable; retain both readings. Single-reader mechanisms are not disagreements to erase: find passage/keep if sound. No decisions from summary-missing excerpts. Unify differently named same mechanisms without identifiers. Also `reply/RECONCILED-INVENTORY.tsv`: proposed_mechanism, practice, readers (A/B/A+B), excerpt_id, decision. Compare general severity without erasing disagreements. Deliver `reply/RECONCILIATION.md`, ten lines/consequences; `reply/ARBITRATIONS.tsv`: pair, finding_A, finding_B, source_marker, decision, reason, reserve. Finish when every divergence has state/incomplete batches identified.

<!-- END-FORMAT -->

<!-- FORMAT:CONTRADICTOR -->

## contradictor

After reader excerpt check; another strong family. Same parts, receipt, map, full reading; no base/catalogue/other repos. Unique prefix. Check every new excerpt; seek lost before withdrawal. Retained omissions enter inventory before classification; resolve errors on both passages, reason refusals. Count delivered/retained/refused; flag repeated cap. Without shell, common-contract JSONL, no guessed repair.

## TO SEND

Contradictor: repo @REPO@; frozen version @SHA40@; `source_id` @SOURCE_ID@; parts @PARTS@ (core selection, share @SHARE_READ@). Source map @SOURCE_MAP@. Other reader's @READER_READING@ (report, inventory, excerpts). Question @QUESTION@.

Read all supplied parts. Seek omissions/errors without repeating reading. Name mechanisms yourself, without expected catalogue. Apply AGENT-CONTRACT.md, including shell-free JSONL fallback.

Deliver AT MOST:

- **5 missed mechanisms:** independently adoptable/refusable ideas visible in supplied code/configuration, absent from reading. Settings/coding methods of inventoried mechanisms are not omissions. Choose 5 most important to question, beyond easiest.
- **3 errors:** reading claims contradicted by parts, or excerpts failing claimed meaning.

Fewer allowed; zero valid without solid findings. Each row has at least one VERBATIM excerpt from supplied parts.

Deliver `reply/MISSING.tsv`, exact header:

```text
missing_id	type	targets	proposed_mechanism	finding	excerpt_id
```

| Column | Content |
|---|---|
| missing_id | `@PREFIX@-M1` to `@PREFIX@-M5` omissions; `@PREFIX@-E1` to `@PREFIX@-E3` errors |
| type | Exactly `missed`/`error` |
| targets | Empty for missed; error: targeted reading excerpt_id or exact mechanism name |
| proposed_mechanism | Plain missed-mechanism name; errors: reading claim. Invent no `M…`/`B…` |
| finding | One/two sentences: code trigger/action/output; errors: actual parts finding |
| excerpt_id | One/more own EXCERPTS.tsv identifiers, comma-separated without spaces |

Deliver `reply/EXCERPTS.tsv`, exact header:

```text
excerpt_id	source_id	path	lines	text
```

| Column | Content |
|---|---|
| excerpt_id | `@PREFIX@-0001`, `@PREFIX@-0002`… |
| source_id | Exact mapped subfolder containing `receipt.json`; never `repo@SHA40`/URL |
| path | Repo file path |
| lines | Frozen file `start-end`, as numbered in parts |
| text | RAW verbatim; replace tabs/newlines with space |

Raw text without added quotes/copied line numbers. Exactly five fields; no missed mechanism without findable excerpt.

Deliver `reply/FEEDBACK.md`: ten useful lines, omission/error counts, beyond-cap leads (one line/lead, no excerpt), unread parts, limits.

<!-- END-FORMAT -->

<!-- FORMAT:CROSS-EXAMINATION -->

## cross-examination

All batch new items, checked excerpts/context, full base/content/definitions. Family differs from readers/classifier, otherwise declared limit. Only confirmed new items get identifiers; keep aliases, variants, discarded. Recalculate contributions/curve, enrich content before next batch.

## TO SEND

Cross-examiner: announced new items, excerpts/code @NEW_ITEMS_AND_EXCERPTS@. Full base/retained content @CONTENT_TSV@. Cited code parts @PARTS@.

Seek why every announced new item IS NOT new. Compare every contribution against ALL content definitions, never names. Read cited code around excerpt before decision.

One verdict/contribution:

| Verdict | Meaning | Requirement |
|---|---|---|
| confirmed_new | Idea independently retained/refused from every content row; no row covers it under any name | Reason: difference from named closest row |
| variant | Same content idea; different implementation, setting, condition | Row `base_id`; difference |
| discarded | Off topic, implementation detail without decision, or unshown by cited code | Reason |

Coding methods, numerical settings, usage conditions are variants, never new mechanisms. confirmed_new/variant doubt: variant, state doubt.

Group confirmed_new contributions across repos by same idea: one group/idea regardless repo count. Never group neighbouring independently adoptable ideas.

Deliver `reply/CROSS-EXAMINATION.tsv`, exact header:

```text
contribution_id	repo	verdict	base_id	group	closest_row	reason	excerpt_id
```

`group`: shared label (`G1`, `G2`…) for confirmed same-idea contributions, otherwise empty; invent no `M…`/`B…`. `closest_row`: closest content identifier, even confirmed new.

Deliver `reply/GROUPS.tsv`: `group`, `proposed_name`, `proposed_definition` (one sentence), `contributions`, `repos`. `reply/FEEDBACK.md`: ten lines, verdict counts, doubtful cases, limits.

<!-- END-FORMAT -->

<!-- FORMAT:INDEPENDENT-CROSS-CHECK -->

## independent-cross-check

Freeze inputs before first reply, other family or declared limit; no first deep-search report/candidate/bibliography/conclusion. Separate seeds, declare shared ones. Identical targets/formats; attach TEMPLATE-LITERATURE.md. Check archived passages, protocol default five distinct pages. Abstract never full text; no delivered figures without passage. Traces separate call/download/reading; duration insufficient. Explicit gap: new funded folder or declared partial. No manually calculated stop.

## TO SEND

Actually read each cited page as question requires. Keep URL/public identifier, version, marker, verbatim passage in `reply/READINGS.tsv`. Count queries, opening actions, distinct source pages, read texts separately. Engine results, `find_in_page`, records, calls alone never establish reading. `other` results with opened views and successful WebFetch attest openings; always check passages. Access/bound blocking necessary reading: deliver actual volume/missing pages; pass incomplete. Never pad with off-topic pages. First bibliography field: URL, W, DOI or arXiv; local labels only in contribution columns.

Independent bibliography search at @DATE@ on @MECHANISM_PUBLIC_DEFINITION@, angle @DISTINCT_ANGLE@. Start @SEEDS_CHOSEN_SEPARATELY@. Use @REAL_ACCESS@; search words, reprises, critiques. Open sources; seek negative results/antecedents. Read independently supplied @CANDIDATES@; new leads with provenance. Receive no first-search replies. Attempt no unavailable private access.

Deliver `reply/@NAME@.md`, target @VOLUME@: ten lines; exact operation/parameters; variants/genealogy; measures/comparators; conditions/failures; minimal recipe/proposed test; open questions; negative searches/queries. `reply/@NAME@-BIBLIO.tsv`, target @BIBLIO_TARGET@: identifier/year/title/role/found_by/reading/contribution, seven tabbed columns. Roles founding/central/variant/measure/critique/antecedent/neighbour; reading text/abstract/title. Public URL/identifier first. Give exact seed/link direction supplied by orchestrator. Without references, read text bibliography or record inaccessible. Infer no coverage from zero graph counts.

## Validate TSV before delivery

Apply attached TEMPLATE-LITERATURE.md: seven raw columns, six real tabs, public identifier first; no assumed aliases. With shell, $SKILL/tools/normalise_bibliography.py; otherwise raw, orchestrator validates/keeps diagnostics on receipt. Form proves neither reading nor identity.

Also MECHANISM-LINKS.tsv linkages: `pass`, `identifier`, `mechanism`; public identifiers identical to BIBLIO, orchestrator-supplied mechanisms. Without shell, raw; orchestrator runs all validators on receipt.

<!-- END-FORMAT -->

<!-- FORMAT:COMPARISON -->

## comparison

Exact description in SYSTEM.md; mechanism base insufficient. Without description: undone, no starting advice.

## TO SEND

Receive QUEUE.tsv, sheets, SYSTEM.md. Each mechanism: `already done`, `not applicable`, `absent`. Quote exact description sentence supporting interpretation. Absence interprets described scope; never claim system inspection. Insufficient description: request clarification before file; invent no citation.

Deliver COMPARISON.tsv: `mech_id`, `status`, `citation`, `observed_defect`. One row/mechanism, including discarded/contested support. `observed_defect` empty without related defect; otherwise exact describing sentence. Citations prove reasoning provenance, never correctness.

<!-- END-SEND -->

## Receipt

Run `python3 -I "$SKILL/tools/compare.py" QUEUE.tsv SYSTEM.md COMPARISON.tsv`: exact coverage, valid status, present citations. Review mechanism/defect link. Assembly highlights absent mechanisms targeting observed defects, excludes discarded/contested support; no priority numbers. Attach description/comparison.

<!-- END-FORMAT -->

<!-- FORMAT:VARIANT-SYNTHESIS -->

## variant-synthesis

Queue, catalogue/base, variants/cross-examinations with checked excerpts, tally. Different reader family if possible. At most eight sourced additions/mechanism; remove unsupported additions, return excess. Attach VARIANTS.tsv to writer; never distinct mechanisms.

## TO SEND

Mechanism @MECH_ID@, @DEFINITION@. Existing base statement @BASE_LINE@. Variants/excerpts @VARIANTS_AND_EXCERPTS@. Tally @TALLY_LINES@.

Reduce to AT MOST EIGHT useful implementation additions. Merge same-meaning variants. Discard existing base content, mere renamings, unshown claims.

Type additions:

| Type | Meaning | Requirement |
|---|---|---|
| coding_method | Distinct implementation (structure, operation order, check location) | Path/lines |
| setting | Parameter/observed VALUE (threshold, timeout, budget, trial count) | Code-copied value/unit; range across repos |
| condition | When used, disabled, bypassed | Code/configuration trigger |
| pitfall | Failure/withdrawal from code, comments, removals | Showing passage |

Deliver `reply/VARIANTS.tsv`, exact header:

```text
mech_id	addition_id	type	addition	value	repos	excerpt_id
```

`addition`: one sentence. `value`: empty except setting. `repos`: observed repos, comma-separated. `excerpt_id`: at least one checked excerpt. At most eight rows/mechanism. No measured effect without measuring piece.

`reply/FEEDBACK.md`: ten lines, merged/discarded variants/reasons, conflicting repo settings, limits.

<!-- END-FORMAT -->

<!-- FORMAT:SHEET-ADDITION -->

## sheet-addition

Candidate, product contract, reports, bibliographies, merge/new texts with version/marker; never titles alone. Offline, before/after versions. Check every new item; update grid/usage/contributions/excerpts. Independent changed-text review mandatory after additions.

## TO SEND

Add to @MECHANISM_OR_SECTION@ solely from pieces/@MODE_EDITORIAL_CONTRACT@. Guide: TEMPLATE-SHEET.md; synthesis: human plan, no sheet YAML. Read each new TEXT @TEXTS_NOVELTIES_VERSIONS_MARKERS@. Read two main reports/bibliographies fully; keyword-search additions. Inventory new source, role, reading, new/contradictory points. Each decision: new practice (or synthesis conclusion/section), variant, contradiction, strengthened bound, withdrawal, reasoned no effect. Compare sheet/synthesis content; keep identifiers, aliases, objections. Focus new central sources, measures, critiques.

Deliver completed sheets/synthesis sections under `reply/`, preserving sources, parameters, scopes, observed/reconstructed. `reply/ADDITION.md`: ten lines, changes, weakened/withdrawn recommendations, reservations. `reply/ADDITION-DECISIONS.tsv`: new_source, role, reading, object_id, decision, passage, change, reserve. Never pad absent sources. Addition complete only when each important new item has passage-justified decision. Inaccessible source: partial, reservation with missing passage, suspended conclusion, action/handover owner; never count as completed integration. At bound, exact untreated items; never claim final verification finished.

<!-- END-SEND -->

## FOR THE ORCHESTRATOR — addition check

### Keep bounds and formats

Keep protocol batch/package word/sheet maxima; replace/tighten before adding. Excess requires orchestrator editorial decision/revised checking budget. Apply attached TEMPLATE-SHEET.md. Link new central sources into citation/link loop/actual round; never reset counter.

### Check candidate

Invent no $SKILL/tools/assemble.py sheet mode: it requires INDEX.md/full package. Full candidate (`guide/INDEX.md`, ROLES.md#guide-index, annexes, assembly without `--final`) precedes additions (SKILL.md, step 10); orchestrator creates missing candidate first. Before final receipt, replace changed files only in **full candidate copy** with dependencies; run $SKILL/tools/assemble.py SOURCE NEW_DESTINATION --report NEW_REPORT with actual supplied register/piece options. Agent runs locally only with tool/dependencies; otherwise request orchestrator execution before reuse. Keep per-sheet checks/candidate confirmation; isolated sheet without mechanism never validates.

Also receive current `QUEUE.tsv`; report new items affecting fact class/discard without editing queue.

<!-- END-FORMAT -->

<!-- FORMAT:FIGURE-CHECK -->

## figure-check

Frozen candidate/versioned inventory under HANDOVER-AND-CLOSURE.md: classes, index figures, sheet verdicts, script-checked excerpts. Second pass for written-out numbers; reconcile identifiers after regeneration. Initially ≤150 occurrences/batch, reduce from difficulties/pilot; whole package/all dependencies readable. On receipt, sample impossible checks; reassign untreated within budget.

## TO SEND

Check @BATCH_AND_VERSIONS@ within @EXPLICIT_SCOPE@: list by fact class, index figures, sheet verdicts, repetitions/sources. Reconcile all scope identifiers. Each occurrence: external source/version/passage, task, population, model/conditions, trials, comparator, budget. Check value, unit, denominator, period, meaning. Flag jointly changed factors/causal extrapolation; distinguish available/executed, time/regression, partial/total cost.

Classify confirmed/distorted/not found/impossible to check. Explicitly seek missing sources; allow contradictory/unfindable. Propose withdrawal/bound without convenient substitute references/remembered values. `reply/FIGURES.tsv`: occurrence_id, file_marker, version, claim, value, source_version, excerpt, scope, verdict, proposed_correction, reserve. `reply/CHECK.md`: ten lines, inventoried/treated by verdict, impossible checks, consequences, linked occurrences to correct everywhere. Finish with state for every batch occurrence or exact untreated occurrence_id/handover batch at bound; remove none from inventory. Separate citation presence, fidelity, backing strength.

## Require reading per checked claim

Invent no minimum duration: speed proves no defect, fifteen opened pages guarantee no numerous-claim checking. **Every distinct checked claim** requires relevant original passage/context sufficient for unit, denominator, scope; keep source/version, marker, excerpt. Reuse readings for identical repetitions only by linking identifiers/conditions. Constructed totals: inspect every input.

Before “impossible to check”/“not found”, list sought source, attempted queries/access, results, precise obstacle, handover solution; never substitute for “untreated at bound”.

<!-- END-FORMAT -->

<!-- FORMAT:FINAL-REVIEW -->

## final-review

Full frozen candidate/originals; same review/figure hashes. Budget up to three bounded calls/batch targeting two usable; publish attempted/received/usable. Pilot-calibrated disjoint file batches, whole package for relations, cross-cutting pass. Each independent coverage covers every batch; full/partial/unread states per file/hash. Reconcile manifest, reassign exact remainder; arbitrate every remark on pieces. Review addition changes; replay affected trial answers.

## TO SEND

Review @VERSION_TO_DELIVER@: sheets, YAML, sources, aliases, index, links, priorities, walks, entry pages, requested exports. Examine fidelity, figure scope, prescriptions, transpositions, confounders, reconstructed recipes, false internal evidence, relations, broken links. Compare header/body evidence, supposed impact/basis, frequencies/denominators/statuses/cooccurrences; flag untried uses/unstudied relations.

Check sentences exceeding evidence: reduces, avoids, guarantees, never, always without cited measure → describe procedure or cite conditional measure. Figures/units identical to source: percentages/points never interchangeable, even after correction. `python3 -I "$SKILL/tools/candidate_sentences.py" CANDIDATE --out SENTENCES.tsv` lists pattern candidates/file/line; also read unflagged sentences.

Find multi-source comparisons citing one source: cite other compared passages or bound sentence to established source.

`reply/REVIEW.md`: ten lines, figure/mechanism/conclusion summary, limits, reviewed version. `reply/DEFECTS.tsv`: id, file_marker, version, category, finding, original_source, reasoned_gravity, expected_correction, state, confirmation_version. Unsourced memory: hypothesis. List unreadable pieces/effects. After edits, check actual delivered version; keep corrected not confirmed until confirmation. Never hide contradictions through reading order.

### Deliver batch coverage

Read only @BATCH_FILES@ fully within @DURATION@, package access for dependencies. Also `reply/REVIEW-COVERAGE.tsv`: file, version_sha256, state, last_read_marker, examined_dependencies, rest. Claim only actual completed reading; name unread files/sections. Cross-cutting pass: give examined relations/walks with both endpoints.

<!-- END-SEND -->

<!-- END-FORMAT -->

<!-- FORMAT:REVIEW-ARBITRATION -->

## review-arbitration

Reader differs from remark writer; actual package, originals, opinions, no expected correction. Wait both branches/explicit deadline. ≤60 remarks/batch; input=output identifiers, no duplicates/intruders, including dismissed ones. Preserve register before correction.

## TO SEND

Every @REVIEWS_AND_VERSIONS@ remark: find original passage/guide representation. Classify confirmed/partly confirmed/refuted/unverifiable; source, marker, excerpt, consequence. No remembered assertions as facts. `reply/REVIEW-ARBITRATION.tsv`: remark_id, version, verdict, source_marker, excerpt, justified_correction, reserve. `reply/ARBITRATION.md`: ten lines/counts. Treat ALL received rows, one/remark_id, even shared reasons: group explanation, retain identifiers. Decide on checker excerpt/version if sufficient; open original for fidelity doubts. At bound, remaining rows: “untreated”, reserve/handover; never completed arbitration. Finish every row state; publish received=delivered, finalised/untreated. Arbitration mode edits no files. Separate post-correction/regeneration confirmation mission compares before/after, arbitrated decision, hashed @CORRECTED_VERSION@. Classify confirmed/corrected not confirmed/introduces error; give checked passage. Applied declaration alone never confirms.

## Blocking check

Also DEFECTS.tsv (`remark_id`, `gravity`), checkable REVIEW-ARBITRATION.tsv: `remark_id`, `decision`, `piece`, `excerpt`. Keep useful version/verdict/reservation columns. Decision: corrected, withdrawn, kept with reason, reserve. Every major defect requires first three decisions, local package-relative piece/exact passage. Corrected: post-correction passage; withdrawn: correction register quoting removed passage/version; kept: justifying evidence. Global reservation insufficient. `python3 -I "$SKILL/tools/review.py" DEFECTS.tsv REVIEW-ARBITRATION.tsv PACKAGE_ROOT` also requires identical identifiers, no duplicates/intruders. Final assembly applies to registers under review/.

Confirmation is bounded/funded mission, scope question, two passages/hashes under [COMPLETION-AND-LINKAGE.md](COMPLETION-AND-LINKAGE.md). Existing citations never suffice; count/deliver unconfirmed corrections explicitly. Check TSV widths before transmission with $SKILL/tools/review.py and $SKILL/tools/collect.py.

<!-- END-FORMAT -->

<!-- FORMAT:CORRECTION -->

## correction

Authorised files/decisions only; authoritative inputs, arbitration, versioned evidence. Correctors' files disjoint; one writer/file. Keep before/after/register, regenerate, confirm in separate mission; same for orchestrator.

## TO SEND

Correct only @FILES_ALLOWED_AND_HASHES@, authoritative @PRODUCT@ inputs. Apply @ARBITRATION_AND_VERSION@ confirmed/partly confirmed decisions within justified scope only; leave refuted/unverifiable unchanged. Find passage, check version/precondition before each replacement. Text replacement requires expected occurrence count; stop correction if different. Defer unauthorised changes/absent-piece dependencies.

Apply attached AGENT-CONTRACT.md; keep sourced documentary limits.

Apply single attached TEMPLATE-SHEET.md contract, fields/sources included.

Deliver full corrected files under `reply/`, relative paths retained. `reply/CORRECTIONS.tsv`: defect_id, arbitrated_decision, file, marker, before_sha256, before, after, after_sha256, state, reserve. Use applied/not applied/partial; one identifier/defect, all occurrences. `reply/FEEDBACK.md`: ten lines, changes, failed preconditions, missing pieces, corrections awaiting confirmation. Never confirm own work.

<!-- END-FORMAT -->

<!-- FORMAT:GUIDE-INDEX -->

## guide-index

Prepare before addition/review/trial; ≤6 000 writer words, added navigation separately. Products solely STEPS.json; candidate without --final, confirmed changes.

## TO SEND

Write title, question, period, version, success definition. Present QUEUE.tsv calculated fact classes/four dimensions: coded systems, prescribed-only, support, confirmed measure. Assembler places summary after useful text; never reorder by judgment. Navigate by mechanism, objective, prerequisites, links to sheets/descriptors. No priority numbers.

Show base contributions: new, variants/target base_id, counted duplicates. Explain present means program-read code/configuration; prescribed means brief; partial distinct; absent concerns read pieces only. Presence proves neither success nor measured contribution. Known open-code success counts, unknown denominator.

Separate DISCARDED.md/CONTESTED-SUPPORT.md, pieces, limits, expected handovers. No advice from mechanisms without deliverable sheets. Publish sizes, checks, scope reductions with matching markers. Failed truth checks require correction/revalidation or withdrawal; written reservations never bypass.

If SYSTEM.md provided, attach checked COMPARISON.tsv: highlight absent mechanisms targeting observed defects, without priority order. Without description, comparison undone/no starting advice. Launch no trial; what_to_measure stays proposal.

<!-- END-SEND -->

## Attachments

Attach BASE, CONTRIBUTIONS/counts, catalogue, SUCCESSES, GRID, USAGE. Also class-calculation pieces: judgment/CANDIDATES.tsv, DECISIONS.tsv, CLASSES-PARAMETERS.json, EXCERPTS.tsv, EXCERPT-CHECK.json, tally/SAMPLE.tsv, SUPPORT-OPINIONS.tsv, SUPPORT.json, MEASURES.tsv (header-only accepted). QUEUE/LIST-BY-CLASS generated from --queue, no competing guide copy. Check hashes match current pieces. Private archives outside public package; retain source-check access.

Sheets: stable E-M…; descriptor MECHANISM-M…. Identifiers imply no priority. Check final-layout links. Sources [S1], [S2] defined in same text; never ranges. Measured effects also cite [measure:excerpt_id].

Report supports/sampled by status, unchecked pairs/cases, calculated counts, exact end reason. Campaign summary lists each post-review correction/confirmation or not confirmed. Delivered handover exactly copies work closure under HANDOVER-AND-CLOSURE.

<!-- END-FORMAT -->

<!-- FORMAT:TRIAL-READER -->

## trial-reader

Candidate alone to two different-family readers; nothing to decoy. Hide scoring/traps from readers. Judge: candidate, scoring, anonymised answers; map separate. One role block/mission. Verdict calculated after decoy/judge; actual gaps: inconclusive/matching DECL, never agent-default marker.

## TO SEND

<!-- ROLE:reader -->
### Reader block with delivery

Answer @QUESTIONS@ solely from @DELIVERABLE_AND_VERSION@, no external search. Per question: answer, backing passage/file, delivery's open limit. State when delivery has no answer. `reply/RESPONSE.md`, `reply/NAVIGATION.tsv`: `question`, `opened_files`, `passage`, `difficulty`.

<!-- END-ROLE -->
<!-- ROLE:decoy -->
### Decoy block without document

Answer same @QUESTIONS@ without document/external search. Distinguish established facts, hypotheses, unknowns. `reply/RESPONSE.md`.

<!-- END-ROLE -->
<!-- ROLE:judge -->
### Judge block

Score @ANONYMISED_ANSWERS@ against @DELIVERABLE_AND_HASH@ and @SCORING@. Seek no answer origins. Per question: correctness, passage fidelity, applied conditions. Never reward cautious refusals where delivery gives precise answers. `reply/NOTES.tsv`: `answer_id`, `question_id`, `note`, `maximum`, `expected_passage`, `justification`. `reply/TRIAL.md`: ten lines, possible ceiling, errors, delivery gaps.

<!-- END-ROLE -->

<!-- END-SEND -->

<!-- END-FORMAT -->
