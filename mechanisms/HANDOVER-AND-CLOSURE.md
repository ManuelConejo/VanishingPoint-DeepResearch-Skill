# Handover and delivery

Keep authoritative inputs separate from assembled outputs. After replies, major checks and step ends, call $SKILL/tools/handover.py with STEPS.json identifier, done, next action, mission state. Latest point governs: check processes/register before repeating old actions.

Handover gives objective, person's words, success definition, grain/catalogue/date, authoritative source/version, tools/aggregate hash, access/quotas, actually active missions, received/checked/integrated artefacts, open decisions, next commands, balance. Keep raw bibliographies, contribution counts, stop reasons, reductions, missing searches. Every time comes from $SKILL/tools/clock.py; launch never proves completion.

Package retains subfolders/relative links. Checkers receive whole folder or every batch dependency. Check transport incidents against actual package before calling them product defects. Figure checks cover list by class, index figures, every sheet verdict: versioned occurrence inventory, second pass over written-out numbers, reconciled identifier sets. Initial maximum 150 occurrences/batch; reduce from pilot. Arbitration: at most 60 remarks. Sample impossible checks on receipt; reassign untreated identifiers within budget. Mechanically check every excerpt.

For review, measure words/files; disjoint file batches, whole package available for relations, cross-cutting pass for index/navigation/coherence. Each file records version, hash, words, batch, reader, fully/partly/unread. Each of two independent coverages covers all batches; two halves never equal two full reviews. Publish attempted/received/usable and limits. Check structure, citations and substance separately.

Authorised corrections affect arbitrated inputs. CORRECTIONS.tsv keeps defect_id, file, before/after hashes/text, state. One writer/file. Regenerate derivatives; confirm scope on actual delivered version under COMPLETION-AND-LINKAGE.md. Same requirements after orchestrator edits. Unchanged occurrences inherit verdicts only with identical source, context, condition, dependencies. Sheets changed after additions need review; affected trial answers need replay.

Keep each candidate with distinct manifest/reports; move old frozen versions before replacement. Version names carry no validation. Open package after final generation: licences, necessary pieces, resolved references, guard, private construction excluded. Check rendering only of requested, present formats.

CAMPAIGN-BUDGET.json holds missions, max_brief_words (default 900), register, relative dirs; deadline uses start_utc with timezone and duration_seconds. MISSIONS.tsv: date_utc, mission, state, detail; folders/register cover exactly identical missions. STARTS attests departure, FINISHED actual exit code. Never turn intention into marker. Host stops descendants/provides traces; zero proves no substantive check.

END.json has one exact reason: mission budget exhausted (zero balance), time exhausted (deadline reached), computed stop (last curve stop=true), decided stop (explicit reason_detail). Unspent reserves are not exhausted.

Required order: $SKILL/tools/final_state.py calculates COUNT-SUMMARY.json, SOURCE-ACCOUNTING.json, FINAL-CORRECTIONS.json, CAMPAIGN-SUMMARY.md. $SKILL/tools/assemble.py prepares candidate without --final in fresh folder, report outside package. Check candidate/close missions. $SKILL/tools/handover.py --status closed --assembly with receipt --deliver-to guide checks counts/hashes, writes point, itself copies HANDOVER.md/CLOSURE.json. Finally $SKILL/tools/assemble.py --final --campaign with queue/grid recalculates checks. Every post-candidate change requires another cycle.

Announced counts use calculated COUNT fields. Summary lists every correction and confirmation; without scope check, write not confirmed. Attach portable evidence, full check folders, access decisions; exclude private indexes. Truth guards block independently of administrative closure.
