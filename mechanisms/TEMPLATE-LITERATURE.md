# Talks and literature pass

This pass belongs to skill. It adds practices/measures poorly shown by code. Assign no mission to another installed research tool.

## For the orchestrator

1. Name angles, order under protocol mix (TRACK-MIX.md), objects; impose no angle count. Keep at least one catalogue-blind researcher. Prepare every brief before first departure, each under `MAX_BRIEF_WORDS`.
2. Prepare initial missions per track, successors under $SKILL/tools/track_mix.py/revised budget. Independent batches may depart together with reserved slots; otherwise use identified successive missions, never call simultaneous. Keep deep-search/cross-check pair and broad blind researcher; give cross-checker no first deep-search replies. Check MISSIONS.tsv times.
3. If workstation has database/broker, run search, references (cited works), citing works before departure. Attach all three lists with identifiers, provenance, query, date to EVERY researcher's pieces. Attach empty results as empty; declare refusals. Never replace available access with web alone. Blind-channel lists stay catalogue-independent. Web-only fallback requires no usable database/broker. Main search uses angles/words: `python3 -I "$SKILL/tools/mini_db.py" harvest base.sqlite --search QUERY` for academic records; `python3 -I "$SKILL/tools/mini_db.py" refs base.sqlite IDENTIFIER`, `python3 -I "$SKILL/tools/mini_db.py" citing base.sqlite IDENTIFIER` for relations; `python3 -I "$SKILL/tools/search_content.py" QUERY CONTENT.tsv` for literal identifiers in public transcripts/material; found talk addresses/bibliographies, then `python3 -I "$SKILL/tools/archive_source.py" URL pages` for texts. Researchers read exported records/archived texts; orchestrator runs tools/attaches outputs if unavailable in mission. No external local client required.
4. Collect without verification filtering. Keep every lead, angle, query; collect sources, then classify against `mechanisms/CONTENT.tsv`. Afterwards check decision-bearing pieces/all code excerpts. Seek lost passages before exclusion. Different-family cross-examination for new items.
5. Merge sources with $SKILL/tools/bibliography.py merge; keep observations per researcher. Cross-reading checks contributions/contradictions on pieces.
6. After each full batch, write `literature/SEEN.tsv`: `repo`, `mechanism_id`. `repo` means identified batch, never researcher. One row/confirmed seen mechanism; if none, empty identifier row. Deduplicate identifiers globally. Add confirmed items to CONTENT before next batch.
7. Calculate stop: `python3 -I "$SKILL/tools/curve.py" literature/SEEN.tsv literature/CURVE.tsv --kind literature --min-repos 3 --window 2 --threshold 1`. Initial protocol-declared choice: at least three complete batches, none new across last two (`--min-repos 3 --window 2 --threshold 1`). Campaign choice, never measure. Only last `stop=true` authorises “appears saturated for literature”. Truncated batches/important pending work forbid this. Budget/refusals/caps yield “budget exhausted”/“partial”, never saturation.
8. Complete guided tally for new items; record angles, queries, read material, contributions, curve, gaps in WIDENING.md.

Check every researcher: `python3 -I "$SKILL/tools/check_readings.py" READINGS.tsv pages SUMMARY.json --from-tsv --floor MIN_PAGES_READ`. Minimum necessary, never proof of careful reading. If missed, declare “reduced to…” in skipped/ and index. Index gives confirmed/total candidate passages before exclusion, confirmed share, distinct-page count. Refused passages remain denominator; no figures from them support index.

Orchestrator validates/converts replies without shell profiles. Raw TSV, no CSV quoting; read with `csv.QUOTE_NONE`. Bibliography retains seven columns.

Without shell, orchestrator archives every address/checks every passage with $SKILL/tools/check_readings.py; floor depends on archives. Author abstract pages are not full papers. PDF: request same-version HTML/text; otherwise attach extracted text with pages/PDF hash, orchestrator visual check. Without verifiable text, unconfirmed reading/declared deficit. $SKILL/tools/archive_source.py keeps unsupported original PDF without closing host; standard library extracts no PDF. Intermittent refusals: only the internal transport manages bounded pause (60 s, one retry only on 429/503; longer requested delay: stop). Other refusals close batch; no orchestrator loop.

## TO SEND

Question: @QUESTION@. Angle: @ANGLE@. Period: @PERIOD@. Pieces/access: @PIECES_AND_ACCESS@. Catalogue: @CATALOGUE_OR_BLIND@. Duration/bound: @DURATION_AND_BOUND@. Minimum: @MIN_PAGES_READ@ distinct archived pages, protocol-defined (default 5).

Search angle using supplied tools/attached pieces. Collect first; never triage through verification during collection. Distinguish transcript, subtitles, slides, abstract; records/summariser passages are not read texts. Before citation, require/read $SKILL/tools/archive_source.py archived-page text. Without shell, request verbatim passages, address, marker from page reader, no summaries. If unavailable, keep unconfirmed lead/request text from orchestrator. Without passage found in text: mark “unconfirmed”, keep lead; no figure enters index. Seek contradictions/negative measures. Respect SKILL.md access policy.

Deliver `reply/BIBLIO.tsv`, seven real-tab-separated fields:

```text
identifier	year	title	role	found_by	reading	contribution
```

Roles: founding, central, variant, measure, critique, antecedent, neighbour. Reading: text, abstract, title. Invent no alias/reading level. Deliver `reply/READINGS.tsv`: `url`, `passage`, `marker`, `date` (`YYYY`, `YYYY-MM`, `YYYY-MM-DD`, published precision), `relevant` (yes/no). Deliver `reply/CONTRIBUTIONS.tsv`: proposals, sources, passages; no invented catalogue identifiers. Deliver `reply/FEEDBACK.md`: ten lines, queries, material, limits, uninvestigated leads, bound state. Deliver partial even after failure.

<!-- END-SEND -->

# Bibliography contract for researchers

Seven UTF-8 fields: identifier, year, title, role, found_by, reading, contribution. Six real tabs, one physical line/source; no enclosing quotes, internal tabs, empty lines. `n/a` for unknown values. Roles: founding, central, variant, measure, critique, antecedent, neighbour. Reading: text, abstract, title. First field: public URL, W, DOI or arXiv, never local label. At most one identifier/type; aliases only after record verification; uncertain associations in contribution.

Without shell, deliver raw; orchestrator validates with $SKILL/tools/normalise_bibliography.py --check, repairs copy/keeps log. Form checks prove neither identity nor reading. Investigate excluded rows; never discard whole pass for one row.
