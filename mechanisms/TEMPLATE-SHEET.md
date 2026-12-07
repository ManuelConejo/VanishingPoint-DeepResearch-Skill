# Sheet format

Attach to writer; also check fields assembler leaves unchecked. Copy class_facts, hypothesis, seen_in, what_to_measure from QUEUE.tsv; base_class/base_id from CONTRIBUTIONS.tsv; code_excerpt from checked excerpts. If authoritative pieces conflict, correct them before sheet. Without shell, $SKILL/tools/mechanical_sheets.py prepares immutable blocks; check on receipt, then $SKILL/tools/check_sheets.py/assembly with grid. Keep writer identity/origin visible.

## TO SEND

Build @CODE@ mechanism sheet from checked pieces. Apply attached TEMPLATE-SHEET.md fields/sections. Keep mechanical blocks. Use bullets, no mechanism rank. Actual writer in writing_origin; for orchestrator, visible “built by the orchestrator; independent review required”. Cap @WORDS_PER_SHEET@ words including descriptor/annexes. Missing piece: partial, gap in FEEDBACK.md. No effect without confirmed measure; prescriptions stay prescriptions. Apply attached AGENT-CONTRACT.md.

<!-- END-SEND -->

# Sheet fields and sections

No numbered lists in delivery outside quoted code: use bullets. No mechanism ranks/order numbers.

---
id: E-XXX-01
title: "<action in fewer than twelve words>"
type: practice # practice | to-avoid
mechanism: "MECHANISM-XXX" # XXX = stable catalogue identifier (M001…); exact filename without .md of attached MECHANISM-XXX.md
step: "<topic-defined path step>"
evidence: "<measured by a third party | measured by the authors | declared | described | prescribed | transposed | built>"
backing_kind: "<measure with protocol | declaration | description | prescription>"
backing_producer: "<authors | third_party | not applicable>"
transposition: "<origin domain and limit, or none>"
cost: "<weak | medium | strong | not established>"
writing_origin: "agent" # agent | orchestrator; actual writer
sheet_status: "<provisional | completed | checked with reservations | checked>"
request: []
goes_with: []
can_replace: []
in_tension_with: []
class_facts: "<class in QUEUE.tsv>"
hypothesis: "<mechanism and effect to test, one sentence without promised result>"
seen_in: "<success case_id where present; counter-cases where also present>"
mechanism_backing: "<contribution measured by third party | contribution measured by authors | presence only>"
what_to_measure: "<metric, unit, comparator, retention threshold>"
base_class: "<new | variant | duplicate>" # against person's base; copy CONTRIBUTIONS.class
base_id: "<B… or M… targeted by variant/duplicate; empty for new>" # copy CONTRIBUTIONS.base_id
code_excerpt: "<main excerpt_id; none if known only from discourse>"
---

# <title>

**One sentence.** <Action/bounded expected effect; force no missing figure.>

**Hypothesis.** <Copy `hypothesis` with supposed cause. Hypotheses are not results.>

**Against base.** <`base_class`: new, variant of `base_id` (difference), duplicate of `base_id` (added evidence/conditions). Keep separate from fact classes.>

## When to apply it

<Three to six checkable conditions, bottleneck, prerequisites, then “Do not apply if…”. Distinguish observed, planned, advised, reconstructed.>

## Code showing it

<Copy main excerpt verbatim in code block: repo, version/SHA, file, lines, then `EXCERPTS.tsv` text. Add two/three explanatory lines: code action, trigger, stop. Without code, write “known only from discourse”, give archived passage. Never substitute pseudocode for existing excerpts.>

## Backing by case

<Uniform-tally (`GRID.tsv`) table, one row/case with present/prescribed/partial/contrary: case_id | case status (success/counter-case/not_measured) | open code (yes/no) | tally status (present/prescribed/partial/contrary) | excerpt_id | measured contribution (third party/authors/no). Per case, one sentence on mechanism implementation. Then unchanged tally counts (present/prescribed/partial/absent/contrary). Separate system success, mechanism presence, causal contribution: presence in successes proves no effectiveness. State denominator unknown.>

## What to do

<Number trigger, action, output: who writes what, where, when, format, adoption/discard/stop. Give published formats if available. Mark constructed/inferred linkages. Anchor every pseudocode line; short core, details annexed. If implementation requested: inspect, necessary decisions, build minimum, prove property, report limits/possible bypass.>

## Known parameters

<Table: parameter | published value | source/marker | scope. Write “no published parameter” if needed. Separate published values/chosen unobserved trial configuration.>

## What is measured

<Each result: value, task/population, models, trials, comparator, equal/unequal budget, measurer, passage [S1]. Distinguish backing kind/independence; state jointly changed factors/absent isolated causality. Mark unmeasured results, prescriptions, transpositions, contradictions. Strongest sheet evidence never validates whole recipe.>

## What makes it fail

<Observed causes/signs with sources. Seek partial-to-complete transitions/contextual withdrawals. Never universalise isolated cases.>

## Assess its usefulness locally

<Start **What to measure**: metric/unit, comparator, retention threshold, quality to monitor; identical to `what_to_measure`. Skill describes trial for reader, never starts it. Propose explicitly constructed local test: simple reference, same resources, results, fair retention/withdrawal condition. Unpublished trials/thresholds: “define for local trial”. Never claim experiment performed. Separate works, checks property, improves result. Separate execution respects mandate/appropriate isolation.>

## Sources

[S1] Identifiers/aliases; title; year/date; URL; original external piece/version; marker/excerpt; deep-searcher/checker text/abstract/title levels. State actual attached piece/licence or absence. Internal abstracts, panel opinions, raw candidates are not read external sources. List uncheckable citations/reservations and recommendation impact.

## Template contract

One definition/line, exactly `[S1] …`, `[S2] …`, no bullet/indent. Cite separately (`[S1], [S2]`), never `[S1–S2]`/`[S1-S2]` ranges. Keep public identifiers in each definition. Assembler tolerates Markdown bullets, never expands ranges.

Match `id: E-XXX-01` to `E-XXX-01.md`, `mechanism: MECHANISM-XXX` to present `MECHANISM-XXX.md`. YAML accepts only stated vocabularies; `cost` is one closed value, scope in body. All simple fields are YAML strings; four relations are actual identifier lists. Use `evidence: built` for writer-assembled recipes; distinguish source measures/constructed linkages in body, without experimental validation. Keep `backing_kind` in four values; constructed-reasoning provenance creates no new value.

Header retains identity, type, mechanism, step, evidence, backing kind/producer, cost, status, relations, fact class, hypothesis, seen_in, mechanism backing, what_to_measure, base class, base_id, code excerpt. `mechanism_backing` retains three values. Fill sections in order; link every figure to external piece/marker. Recipient must check conditions, operations, stopping without worksite context. Missing required text: “not published”/“not established”; missing relations: `[]`. No empty required simple fields. Initially link only identifiers actually in batch; assembly completes links later.

Number sources per sheet without leading zero. Links relative to final package layout.

For backing checks, “Backing by case” table has exact `case_id | status | excerpt_id | note`; extra columns right. Copy `status`, `excerpt_id`, `note` verbatim from GRID.tsv; authored explanation outside table. Include all mechanism present/prescribed/partial/contrary rows, including not_measured cases. Run $SKILL/tools/check_sheets.py then $SKILL/tools/assemble.py --grid. Give final path plan: under sheets/, link ../code/SHARE-READ.tsv. Code blocks remain verbatim; pseudo-links inside are not navigation.

Brief-only: write “prescribed by brief in…”, never “seen in” in prose/executed presence. Use “Backing by case”, `prescribed`, explicit note. Include prescribed rows in checked table. Passage kind/loading path bound finding; never turn prescription into measured effect. Name not_measured cases explicitly, without implied success.
