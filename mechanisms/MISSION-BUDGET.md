# Mission plan and duration

Before departure, write `MISSION-PLAN.json`: every task, role, object (repo, sheet batch or round), family, actual capability, dependencies, cautious duration and assigned mission. Include reserves, arbitrations, possible retries and checks after correction. Each agent call is one mission, even with multiple tasks; task count is not budget. Local orchestrator commands consume no mission. Declare transfers from agents and any independence lost; never imply a merge.

## Allowed groupings

| Tasks in one mission | Conditions |
|---|---|
| Mapping and triage across repos | Pieces available together; reading budget respected |
| Several pass-2 guided tallies | Closed catalogue, identical columns; full coverage of each repo's read portion |
| Several repo contradictions; triage/success checks on pieces | Agent neither read, triaged nor wrote checked objects; separate task/verdict per object |
| Several contribution cross-examinations | All new items in batch; different family from classifier; content available |
| Variants and sheet writing | Same writer/pieces; independent check retained |
| Review and figure checking | Different family from writer; same hashes; batch within maxima |
| Several sheets for one role | Pieces/volume fit mission; no check omitted |

Never combine: reader/contradictor for one repo; two discard-round judges, including arbiter; writer/reviewer or confirmer of that text; classifier/cross-examiner of its contribution; two groupers; deep-searcher/cross-checker; two blind pilot readers; two trial readers, decoy and trial judge. These roles also cannot share missions across different objects: that leaks information between blind tasks. Judges may handle all candidates of their sole round in their own mission. Separate sessions and declared families remain required even with identical profiles. Writers may correct their text; confirmation requires an independent reader.

## Mechanical check

MISSION-PLAN.json contains `tasks` and `volumes`. Every task keeps id, role, object, mission, family, dependencies. Recalculate volumes after pilot, catalogue, added repo and correction. Volume fields: mechanisms, words_by_sheet, max_words_batch, pairs, pairs_by_batch, sheets_by_batch_check, support_pairs, pairs_support_by_batch, pilot_roles. Pilot roles: reading_a, reading_b, reconciliation, contradictor, ranking, cross_examination, trial_tally, reading_fidelity, tally_fidelity, extraction, writing, usage, fidelity; keep each explicit.

`words_by_sheet` caps each mechanism's total: all sheets, descriptor, annexes. Short target: 300 words total. Size to the cautious cap seen in the pilot, not to the 300-word target. With M mechanisms, W words/batch, w words/mechanism, C pairs, L pairs/tally batch, F sheets/check batch, T sampled pairs, U/support mission:

- R = ceiling(M / floor(W / w)): writing, addition, correction, changed-text review batches; refuse W < w.
- P = ceiling(C / L): tally batches, then one cautious full-tally rerun.
- K = ceiling(M / F): review/confirmation batches. For different writer families, `sheets_per_family` gives volumes; K sums ceilings per family. Never mix writers incompatible with their checker in one batch.
- S = ceiling(T / U): initial support check and one rerun; T includes all four actually sampled statuses.
- H = explicitly listed pilot roles: 13.

**Funded closure = 2P + 4R + 2K + 2S + H + 14 missions.** The 14 fund two judges/arbiter, one review arbiter, four trial missions, three replay missions (two readers/judge), triage check before draw, exclusion cross-reading before grouping, success check. Add other search/grouping missions; deduct listed roles without reserving twice.

Call `python3 -I "$SKILL/tools/budget.py" MISSION-PLAN.json --budget 45`. The tool gives closure, unfunded roles, total minimum and mission shortfall. It refuses incomplete plans even below 45. Exit 2: missing funding; exit 1: invalid plan; neither permits departure. `--count-only` checks technical merges only, never a campaign. Protocol checks still cover batch objects, families and dependencies.

## Reserves and track mix

Keep calculated judgments, arbitrations, support, writing, addition, review, correction, confirmation, trial/replay, deep search/cross-reading. Add critique, pilot, two groupings without base, contradictors, cross-examinations and pass 2. Never reserve listed tasks twice.

Mix chooses only within search funds available **after** reserves. Before new reading, fund its consequences: contradictor, cross-examination, pass 2, sheets/checks. Rerun $SKILL/tools/budget.py after every change, refusal or retry. Guard refusal without departure stays registered but consumes no provider mission; if departure is unknown, reserve cost pending evidence.

## Closing under a deadline

Reserve time as well as missions: record cautious durations and critical path, slots and profiles. Parallelise only independent tasks: preparing trial decoy, checking figures, reviewing frozen candidate. Addition/review may start on it, but every sheet changed by additions then needs funded targeted review. Trial may start on frozen candidate; replay answers affected by corrections. Version names never automatically carry verdicts.

Cut extra angles, then new repos, then sheet size (short sheets, same contract). Stop additions early enough to finish addition → changed-text review → arbitration → correction → confirmation → affected-answer trial. Never drop excerpt checks, independence or decoy to meet promised time. If the minimum chain no longer fits, deliver partial work declaring steps/unconfirmed corrections, without final-validation claims.

## Different writers and orchestrator work

Track per sheet: identifier, actual writer, family, version/hash, reviewer, confirmer. Partition batches by writer family. Both review AND confirmation require another family than the examined version's writer. If correction changes writer, recalculate required family for that version. With two families, one checker may review the other's sheets and another the first's, in separate sessions. Changing sessions within writer family is insufficient; declare missing families without claiming independence.

Orchestrator-built sheets due to budget limits retain every check: `writing_origin: "orchestrator"` and visible “built by the orchestrator; independent review required”. Assembly counts them separately. Never silently transfer work to the orchestrator.

Bound reading, contradiction and pass-2 batches in bytes_source/duration from pilot with cautious margin. On excess, split/recalculate before departure. Single-track triage check precedes draw; never merge with contradictors whose readings depend on it. Newly harvested lists need separately funded triage; otherwise leave candidates untriaged with declared reduction.

Declared reduction: first cut extra angles, then unread next repos and announced out-of-scope mechanisms; finally shorten sheets under the same contract/recalculate. Never reduce excerpts, support, changed-text review, confirmation or decoy to fund more repos. Record before/after volume, reason, effect, handover in PROTOCOL, skipped/ and INDEX with identical DECL marker. If minimum closure no longer fits, no new departure; declared partial delivery, no false final validation.

Before autonomous grain choice, $SKILL/tools/budget.py checks `grain`, `grains`, `missions_already_spent` and closure volumes (COMPLETION-AND-LINKAGE.md). Recalculate proposed broader grain itself. Correction confirmation checks semantic scope, beyond citations. Already-reserved confirmation roles fund it; no duplicate reserve.
