# Support check before writing

## For the orchestrator

Set SAMPLE_SIZE=30/status, SUPPORT_THRESHOLD=0.90/present and seed before draw. `python3 -I "$SKILL/tools/support.py" draw GRID.tsv SAMPLE.tsv --seed N --excerpts EXCERPTS.tsv --repos repos --pages pages --context-window 40` prepares folder. Omitted three paths are sought at topic root (tally parent). Check receipts: git reads frozen commit, archive its members, page its hashed text. Execute no studied source. Missing/changed source: publish no sample.

CONTEXT_WINDOW=40 means lines before/after range; `--context-window` changes it, zero keeps range only. Context retains excerpt, path, numbered lines, other same case/mechanism excerpts. `associated_excerpts`: semicolon-separated identifiers, all in EXCERPTS.tsv. Other-case backing never replaces checked-case evidence.

For repo presents, SAMPLE-check contains frozen-tree copy: files neither writable nor executable, folders non-writable. Never follow links; copy regular files only. Manifest `trees/<source_id>.json`, referenced by `context.tree`, gives version, folder, hashes, omissions, size. MAX_TREE_BYTES=268435456 (256 MiB)/repo, adjustable `--max-tree-bytes`. Above: read-portion files/modules. Require `selections/<source_id>.txt` (one file/folder path per line) or `--selections DIR`. Module means read file's folder/descendants; at root, neighbouring files only. Subset may exceed bound: declare actual size, reduction, omissions; never silently cut. Unknown selection: refuse.

SOURCES.json hashes portable evidence copies/definitions; original references remain in separate private index. Give checker SAMPLE-check/SAMPLE.tsv, never working draw with private references. Transfer entire folder; relative internal paths. Classes recheck private originals/copies. Tree hashes stay in manifests, never repeated per pair. New round preserves previous folder/uses free suffix. `case_ids`: `;`-separated identifiers, no JSON encoding/added quotes; forbid separator inside identifiers. Readers also accept old JSON.

Workstations unable to transmit trees use `--no-tree "workstation reason"`. Page presents also have explicit limit. The summary states: "window only check: weak results may come from a procedure spread across several files". Copy the tool's summary line as is. Threshold unchanged. Fallback never permits ignoring missing sources. Other statuses retain text checks.

SECONDS_PER_PAIR=600, adjustable `--seconds-per-pair`, joins every context; put bound in mission/time tracking. Brief below applies it; tool never times external checkers.

Draw distinct mechanism/excerpt pairs by effective status. Same excerpt/two mechanisms: two pairs. Two statuses/pair: clarify tally. Smaller population: full check. `--draw-only` technical; without context, classes refuse validation. Give other family definitions, sample, folder, without discard opinions.

Folder contains MECHANISMS.tsv/copied evidence; manifest paths relative to manifest folder. Existing selections found by source_id.txt/case_id.txt. Reduced-tree pairs carry tree_limit/omissions; necessary omitted files prevent supports verdict until added/rechecked. Summary lists reduced_trees per pair.

## After opinions

`python3 -I "$SKILL/tools/fold_back_additions.py" GRID.tsv EXCERPTS.tsv SAMPLE.tsv SUPPORT-OPINIONS.tsv NEW_DIR --repos repos --pages pages` creates new grid, excerpts, excerpt check, ADDITIONS.json. Checks sample grid, frozen pieces, each quotation with existing checker; only found additions link to relevant cases. Refuse/list unfound additions. Exit 2: partial refusals to inspect; 1: invalid pieces, no output. Sources intact. Integrate checked outputs in fresh work folder; preserve old files in retired/. Additions neither change status nor automatically revalidate. Redraw/resummarise integrated pieces.

`python3 -I "$SKILL/tools/support.py" summary SAMPLE.tsv SUPPORT-OPINIONS.tsv SUPPORT.json --grid GRID.tsv` publishes opinion/status breakdown/current coverage. Exit 1: invalid pieces; 2: corrections needed. Without present, threshold incalculable. Threshold validates set, but EVERY “does not support”, including diagnostics, lists pair needing correction: correct tally, lower status, remove pair. Exclude its coded system count until correction/recheck. Separate incomplete evidence (weak) from false tally/overbroad mechanism (does not support).

Below threshold, redo ALL historical cases of affected present mechanisms, beyond sampled ones: `python3 -I "$SKILL/tools/merge_tally.py" GRID.tsv CORRECTIONS.tsv NEW_DIR --mechanism M…`. Then excerpts, counts, new sample/summary. Without revalidation: contested support, no sheet, reason in CONTESTED-SUPPORT.md. DECL never excuses correction.

Weak diagnostics alone do not block. Public diagnostic claims identify backing in SUPPORT-CLAIMS.tsv (mech_id, excerpt_id, status) or `[backing:M…:excerpt:prescribed]` (also partial/contrary), requiring supports. Sheets claiming prescriptions require prescribed-backing checks. New pairs/cases stay unchecked in SUPPORT-COVERAGE.json. Changed sampled statuses require redraw. Publish limits, families, rounds, bounds, corrections.

## TO SEND

For each @SAMPLE@ row, read attached MECHANISMS.tsv and definition, status, excerpt, frozen context.

For “present”, start at excerpt; open folder in context.tree manifest. Follow procedure across files: called functions, callers, neighbours. Respect context SECONDS_PER_PAIR (default 600 seconds); on expiry state remaining uncertainty. Without tree, read window only/declare limit. For other statuses, stay within supplied text.

Answer status question:

- present: “Do excerpt/context show procedure actually executed by code?”
- partial: “Do excerpt/context show both coded portion and gap?”
- prescribed: “Does text request procedure without claiming execution?”
- contrary: “Do excerpt/context show procedure contradicting mechanism?”

Present requires actual execution path; partial shows code/precise gap; prescribed shows textual request without inferred execution; contrary shows contradiction with definition. A print/neighbouring name is insufficient. Read each pair: supports if status backed; weak if uncertain; does not support if false tally/overbroad mechanism.

Deliver reply/SUPPORT-OPINIONS.tsv: mech_id, excerpt_id, opinion, reason, additions. Exact opinion: supports, weak, does not support. Precise reason with file/lines. additions cites supplementary passages: JSON object list, string fields path, lines, text; [] if none. Paths relative to pair's repo; preserve words/case, replace passage tabs/newlines with spaces. No declared totals/omitted pairs.

Draw prioritises one present/mechanism before other presences; summary counts mechanisms without checked present. Positive prescribed/partial never validates code. If first definition reference lacks required column, tool tries catalogue/announces fallback. Keep context, corpus, tree, duration bounds. Refuse wholly documentary partials before mission.

<!-- END-SEND -->
