# Code / papers track mix — unmeasured trial

This rule remains unmeasured. Compare with fixed allocation in the next trial; remove if decisions/useful contributions do not change. No recall, cost or quality gain is established.

Record question, inclination, reason and search funds after reserves in protocol. Suggested start: CODE_SHARE=0.7 for “how built, what to borrow”, 0.3 for “state of the art, frontier, what works/results”; PAPERS_SHARE=1−CODE_SHARE. Adjustable choices, never measures. Shares order short trials and break equal-yield ties; they are not final quotas.

Start both tracks early: success/paper researchers during first readings, before judgment if needed. CODE_TRIAL=2 and PAPERS_TRIAL=2 search missions; CODE_FLOOR=2 and PAPERS_FLOOR=2 across campaign. For small budgets, record other strictly positive numbers and pass identical tool options. Pilot reading missions may contribute to trials; its checks are not extra search missions. Attribute each confirmed new item once to its originating mission after cross-examination. Pending-confirmation missions do not yet compete with closed missions. Record closed missions without contributions.

`log/TRACK-MIX.tsv` has exactly:

```text
mission	order	track	mechanism_id	confirmed_new	value	unit	source_read	confirmed_passage
```

`order`: positive integer unique per mission; `track`: code/papers. Multiple contributions repeat mission order/track. Empty missions retain one row: empty mechanism identifier, value, unit, source; confirmations no. Count repeated new mechanisms once globally. Results require finite number, unit, actually read source and confirmed passage, with or without mechanism; novelty is unnecessary. Attribute repeated results (mechanism, value, unit, source) once, to first mission. Human checks also link task, population, comparator and budget to source. Narrative formulas and figures from unconfirmed abstracts never count.

Command: `python3 -I "$SKILL/tools/track_mix.py" log/TRACK-MIX.tsv --budget 12 --code-share 0.7 --code-trial 2 --papers-trial 2 --code-floor 2 --papers-floor 2 --window 3 --priority mechanisms`. Budget is total search missions in this envelope, including closed ones. No network; JSON output; same data/options yield identical choice despite row reordering. Error/budget below trial/floor sums: refuse before departure.

WINDOW=3 means latest missions **per track**, including empty ones. Separate yields: confirmed new items/missions; confirmed measured results/missions. `--priority mechanisms` compares first then second for borrowing questions; `--priority results` reverses them for results questions. Record choice in protocol. Both tied: initial-share deficit, then code before papers on exact tie. No hidden composite score.

Tool gives next track, reason, yields, mission counts, floors. It launches nothing and never decides saturation. Give `--code-stopped`/`--papers-stopped` only after `$SKILL/tools/curve.py` on that track's data; refuse stopping before trial/floor. Both curves stopped: no next track; funds consumed: budget exhausted. Mix chooses next mission, never simultaneous batch size; reassess after each reply before next departure. Prepare deep-search/cross-check pair separately; retain independence. Extra angle missions may form successive waves; incomplete waves never justify saturation.

## Tool registration

Never handwrite TRACK-MIX.tsv. Before departure, call $SKILL/tools/track_mix.py prepare CAMPAIGN MISSION --track code|papers --reason REASON. TRACK-MIX-PARAMETERS.json keeps Python option names. Log current choice in log/SEARCHES.json; another track requires reason. At every observed end, call $SKILL/tools/track_mix.py finish, even after failure/no gain: calculate one row and YIELDS.json. $SKILL/tools/missions.py links registered search missions. No confirmed contribution without checks on pieces.

After checking replies, TRACK-MIX-CONTRIBUTIONS.json lists confirmed contributions with register contribution columns. Only checks on pieces allow confirmed_new=yes. Calling `python3 -I "$SKILL/tools/track_mix.py" finish CAMPAIGN MISSION TRACK-MIX-CONTRIBUTIONS.json` again replaces that mission's rows, recalculates attribution/yields; never edit register. Results may have empty mechanism_id, as in MEASURES.tsv. Attach both registers/YIELDS to package; assembly checks coverage against MISSIONS and mission plan. Yield counts confirmed contributions; it never measures research quality.

A common lock protects registration/end writes: concurrent replies lose no missions. Technical .track_mix.lock stays outside delivery.
