# Complete and link

Record every check with file, version and marker. Failed checks block dependent tasks; independent tasks continue. For reductions, record reason, before/after volume, effect and handover.

At every step end, call $SKILL/tools/handover.py with the STEPS.json identifier. The point closes the current product and checks the previous one: refuse missing/empty files, TSV without data and hollow references. MAX_POINTER_SHARE=0.20 measures the share of rows with references but no extraction; --max-pointer-share allows another value declared in the protocol. COMPLETION-PARAMETERS.json sets MAX_POINTER_SHARE for handover/assembly. Explicit reductions use `skipped/<id>.md` with `[DECL:<step id>:<status>]` identical in INDEX.md and HANDOVER.md or TRIAL.md, consequences and handover. They never replace required products or erase truth checks. Product lists remain solely in STEPS.json.

## Review and corrections

Confirmation is review bounded to changed sentences, context and backing, funded through budget confirmation batches. Ask: “Does the corrected sentence say more than its backing passage?” Never copy general agreement. The reader delivers CONFIRMATIONS.tsv beside arbitration:

```text
remark_id	piece	excerpt	sha256	checker	corrected_sentence	backing_piece	backing_passage	backing_sha256	opinion_scope	reason	mission
```

Paths are package-relative. Hash both entire files. `opinion_scope`: `does not exceed`, `exceeds`, `undecidable`. The corrected sentence exactly matches the arbitrated excerpt in the same piece; backing passage is exact. `mission` identifies the funded, completed confirmation; keep brief/reply in the campaign. The tool checks links, quotations and hashes; the confirmer justifies meaning. Without this check, report/count “not confirmed”, even with an exact citation. Refuse stale confirmation.

Program-built sheets whose “What to do” contains only references belong under “Program-built sheets without extracted recipe”, outside “Borrow first”. Explicit recipes name an action and output, beyond source presence. Mechanical blocks and DECL markers bypass the lexical effect detector; their sources remain checked. Writer prose still requires measured-effect checks. A quoted reserved word explaining vocabulary emits no declaration.

Rename labels: `python3 -I "$SKILL/tools/rename.py" DIR PREVIOUS NEW`. It propagates through tables, blocks and text fragments outside retired, preserving originals there. Recalculate classes, blocks, changed excerpts, support and candidate: text replacement never revalidates old hashes. Review the saved diff; ambiguous labels may have unrelated occurrences. Preserve assembly reports per trial: `trial-report-001.md`, etc. Only passing trials also take the requested name; failures leave it free.

## Measures and papers

`python3 -I "$SKILL/tools/check_readings.py" READINGS.json pages PAPER-PASSAGES.json` keeps confirmed passages/identifiers. Without URL, rows may give `identifier=arXiv:…`: linkage tries HTML archives, abstract, then PDF. Explicit URLs retain their meaning and are never replaced. Passage checks keep hashes/limits.

Annotate every figure in confirmed passages: excerpt_id, mech_id, value, unit, task, comparator, equal_budget. mech_id may be empty; never invent mechanisms to record results. Unitless figures get `no unit`. Missing comparators get `not stated`; equal_budget is yes/no/unknown. Never infer equal budgets from comparator name alone.

`python3 -I "$SKILL/tools/measures.py" PAPER-PASSAGES.json ANNOTATIONS.tsv MEASURES.tsv` imports values, checks presence/coverage, adds source_read and confirmed_passage. Copy PAPER-PASSAGES.json and MEASURES.tsv into the package; omit no confirmed result from the table. Assembly refuses incomplete coverage, even without tally linkage. “backed by papers only” distinguishes mechanisms without coded presence in the portion read; it implies no execution.

## Exclusions and grain

Keep initial excluded population in collection/EXCLUSIONS.tsv (id), opinions in collection/EXCLUSION-CHECK.tsv (id, sample, unjustified). sample is 1, 2 or all; unjustified is yes/no. Reinstated rows remain in this historical population. `python3 -I "$SKILL/tools/exclusion_triage.py" EXCLUSIONS.tsv EXCLUSION-CHECK.tsv SUMMARY.json` calculates the rate. UNJUSTIFIED_EXCLUSION_THRESHOLD=0.20: above it, reread all remaining items or a second sample of at most SECOND_SAMPLE_SIZE=30, limited by remainder. If its rate also exceeds the threshold, reread all. No grouping/new reading before repair. Reinstate unjustly excluded identifiers before departure, with id in collection/REINSTATEMENTS.tsv; the guard requires coverage. Parameters: --threshold, --second-size; campaign guard uses TRIAGE-PARAMETERS.json with threshold and second_size.

Without the person, the budget plan lists `grains`, finest to broadest, with name/volumes; `grain` is the choice, `missions_already_spent` actual expenditure. Include writing, corrections and reviews. `roles_already_funded` subtracts only still-available/completed missions actually covering this grain. The tool refuses a grain that cannot be completed and proposes the immediately broader one; recalculate it. Autonomous mandate never authorises an unfinishable catalogue.

Excerpt checking creates EXCERPT-CHECK-evidence; copy it with the report. The draw keeps SAMPLE-check beside it; copy the entire folder, including read-only trees. Keep original indexes beside the campaign, outside the public package. The assembler copies external structured references into evidence-linked and recalculates layout without changing originals; refuse any absolute path remaining in texts. Redact/recheck old handovers containing such paths before delivery.
