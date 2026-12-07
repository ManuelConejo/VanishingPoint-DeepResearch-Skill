# Missions assigned to host

MISSION is a fresh folder: `PROMPT.txt` brief, `inputs/` pieces, `reply/` reply. One attempt/folder; retry needs fresh folder/reason. Choose actual capability: strong reader, sorter, other-family contradictor, web researcher. ROLES.md blocks define tasks; attach AGENT-CONTRACT.md, never repeat in each brief.

Host supplies actual identity/rights, folder confinement, read-only inputs, shared concurrency cap, duration/descendant stopping, departure/end traces, collection after failure. Declare families, capabilities, known/unknown quotas, access, unverifiable guarantees. Blind sessions share no memory/replies. Prepare deep-search/cross-reading pair before first reply; simultaneous departures require two reserved slots, otherwise declare simultaneity unperformed.

Before departure: check budget, fill TEMPLATE-MISSION.md common block/specialised block with $SKILL/tools/header.py; check whole brief with $SKILL/tools/brief.py --check --max-words N. Protocol sets MAX_BRIEF_WORDS; default 900. Attach necessary formats/pieces only. $SKILL/tools/prepare.py creates copy/manifest; --expected checks indirect pieces. Modes alone never ensure confinement: host checks rights, manifest, hashes under actual identity. After final change, $SKILL/tools/check_outgoing.py runs private name guard across copy; no departure without passing. Redact refused public names from copy; keep original/exclusion register private.

MISSIONS.tsv: date_utc, mission, state, detail. $SKILL/tools/missions.py records preparation, departure, receipt; never launches agents. Preparation reserves cost; departure attests host-observed launch, never intention. Register searches in mix before departure. Host records actual exit code/descendant stopping. $SKILL/tools/collect.py receives texts/manifest; check TSV widths, hashes, names, expected files, substance before integration. Zero exit proves no truth. Unknown end retains reserved cost/blocks closure.

All times come from clock.py. Keep brief, manifest, traces, replies, incidents, refusals, checks. No private mission pieces, even after interruption. Declare missing host guarantees; never call them verified.

## Sequence without launcher

Call tools with `python3 -I "$SKILL/tools/TOOL"`. Substitute protocol paths/values; MISSION sits under missions/ beside MISSIONS.tsv.

- Check `python3 -I "$SKILL/tools/budget.py" MISSION-PLAN.json --budget BUDGET`; fill `python3 -I "$SKILL/tools/header.py" "$SKILL/TEMPLATE-MISSION.md" "$SKILL/ROLES.md" PARAMETERS.json BRIEFS/PROMPT.txt --block IDENTIFIER` (add `--role` for multi-role blocks).
- Check `python3 -I "$SKILL/tools/brief.py" BRIEFS/PROMPT.txt --check --max-words MAX_BRIEF_WORDS`.
- Prepare `python3 -I "$SKILL/tools/prepare.py" BRIEFS MISSION --uid UID --gid GID --private PRIVATE`; guard `python3 -I "$SKILL/tools/check_outgoing.py" NAMES MISSION` under actual identity.
- Register `python3 -I "$SKILL/tools/missions.py" register MISSION --register MISSIONS.tsv --names NAMES --max-words MAX_BRIEF_WORDS` (search: `--track TRACK --reason REASON`); host launches, immediately attests observed departure with `python3 -I "$SKILL/tools/missions.py" depart MISSION --register MISSIONS.tsv --names NAMES --max-words MAX_BRIEF_WORDS`.
- After confirmed descendant stopping, `python3 -I "$SKILL/tools/missions.py" receive MISSION --register MISSIONS.tsv --names NAMES --code REAL_CODE --stop-confirmed` calls `python3 -I "$SKILL/tools/collect.py" MISSION/reply MISSION/intake --manifest MISSION/INTAKE.tsv`, including failures; then check substance.
