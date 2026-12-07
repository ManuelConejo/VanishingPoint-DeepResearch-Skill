# Find repos of working systems

Steps 2 and 8. Seek MECHANISM completeness, beyond systems: thousands of systems, more from every track, while mechanisms saturate quickly. Search THREE tracks: project, code content, hand-maintained lists. None replaces another.

## FOR THE ORCHESTRATOR

Run tool searches yourself; never let agents invent remembered repos. Keep raw outputs in `repos/`, without rewriting. Log every query: track, engine, text, date, result count, refusals.

### Project track

Prepare short queries: topic terms, synonyms, file formats, domain's original languages. One query/call:

```sh
python3 -I "$SKILL/tools/search_repos.py" "QUERY" "$TOPIC/repos/SEARCH-01.tsv" --n 100 --triage stars
python3 -I "$SKILL/tools/search_repos.py" "QUERY" "$TOPIC/repos/SEARCH-02.tsv" --n 100 --triage recent
```

Columns: `repo`, `description`, `language`, `licence`, `stars`, `last_push`, `branch`, `url`. Also run every useful query with `--triage recent`; retain recent low-star projects. Star sorting only broadens search; it decides nothing.

### Code-content track

```sh
python3 -I "$SKILL/tools/search_content.py" "QUERY" "$TOPIC/repos/CONTENT-01.tsv" --n 100
python3 -I "$SKILL/tools/search_content.py" "QUERY" "$TOPIC/repos/CONTENT-02.tsv" --n 100 --engine forge
```

Columns: `repo`, `path`, `fragment`, for either engine. **Keyless engine first** (`--engine without_key`, default): public code-search interface, LITERAL query; supply exact identifiers. **Keyed forge second** (`--engine forge`): when key available, for queries poorly served keylessly. Keys are never required for this track. On refusal, tool stops immediately: record refusal, resume later or switch engine. If both refuse, declare track unavailable in `PROTOCOL.md`/`WIDENING.md`.

**Derive queries from mechanisms.** For each `BASE.tsv` row, write two to four literal identifiers expected in mechanism code: likely function/class, configuration key, brief filename, typical log/error message. Avoid common single words. Keep `repos/CONTENT-QUERIES.tsv`: `query`, `mechanism_id`, `engine`, `output_file`, `results`, `retained_A`.

**Feed the loop.** Add queries after each confirmed new item (ROLES.md#cross-examination). Found repos follow identical triage, draw, stopping rules. Without base, derive initial queries from pilot mechanisms.

### Hand-maintained-list track

Resource lists are repos of annotated links. Lists are never “off topic”: HARVEST them. Find through project queries for domain-language resource lists and triage flagging “list to harvest” (ROLES.md#repo-triage). For each:

```sh
python3 -I "$SKILL/tools/harvest_list.py" OWNER/NAME "$TOPIC/repos/HARVEST-01.tsv"
```

Tool downloads list-repo archive without disk extraction, reads text files in memory, outputs cited repos, file, citation count. Exclude false repos: forge paths that are not repos, example names. Harvested lists are neither read as systems nor drawn.

### Merge, fetch records, triage, draw

Merge all outputs into `repos/REPO-CANDIDATES.tsv`: one row/repo, all provenance retained (`track`: `project`, `content`, `list`). Write repos one/line in `repos/LIST.txt`; fetch records:

```sh
python3 -I "$SKILL/tools/repo_records.py" "$TOPIC/repos/LIST.txt" "$TOPIC/repos/RECORDS.tsv"
```

Tool gives description, language, licence, stars, last push, size, archived, derived; resumes from stop, stops after three refusals. Rerun later, never loop.

Fast reader triages A/B/C/“list to harvest” (ROLES.md#repo-triage), giving each A's form. Harvest flagged lists. Write A in `repos/TO-DRAW.tsv` (`repo`, `track`, `form`; multi-track repos get one row, first finding track). Draw reading order:

```sh
python3 -I "$SKILL/tools/draw_repos.py" "$TOPIC/repos/TO-DRAW.tsv" "$TOPIC/repos/DRAW.tsv" --n "$N_REPOS" --seed "$SEED"
```

Tool draws N repos, alternating tracks/varying forms (engine, agent briefs…), reproducibly. Take `N_REPOS`/`SEED` from `PROTOCOL.md`. Read draw order; no scores/ranks change it. Move to B only after exhausting A. Keep discarded items/reasons.

Record each read repo in `SUCCESSES.tsv`: `open_code`=`yes`, `status`=`not_measured` without measure, justification in `decision_reason`.

### Access and fallbacks

Services limit rates. Keyless searches may be refused on shared addresses; downloads may slow. Apply in order:

1. **Declare.** Log refusals/limits and access state in `PROTOCOL.md`. Never bypass: no address changes, borrowed identity or browser.
2. **Keyless content engine.** Content track starts keylessly.
3. **Optional key.** VP resolves `VP_GITHUB_TOKEN` by its single key rule; never write/display a key. A missing key produces a skipped or degraded receipt with its variable name; service refusal and access locks never mean nothing found.
4. **Host broker.** With `VP_KEY_BROKER` active, authenticated requests go through the host broker only, within its cap.
5. **Slow resumption.** Resume later manually, with long pauses; tools stop on refusal, never loop restarts.
6. **Archive fallback.** On git-channel refusal, freeze archive: `python3 -I "$SKILL/tools/freeze_archive.py" URL_HTTPS "$TOPIC/repos"` (one attempt, https only, no disk extraction; `receipt.json`: `track`=archive).

Record redirects are set aside in log .discarded.tsv; batch continues, reduced. Refusal without explicit delay closes track. Only tool may pause boundedly (at most 60 seconds, one retry only) on service Retry-After; no orchestrator query loop.

## TO SEND

Use ROLES.md#repo-triage (A/B/C/list to harvest, form), then ROLES.md#mapper for drawn repos (paths to read). Agents never search repos themselves, score or rank.

Access: documented interface first; otherwise public pages, declared user-agent, cache, at most one request/two seconds/host. Stop on refusal/limit. No bypass; exclude services prohibiting automation.
