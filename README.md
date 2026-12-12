# VanishingPoint (VP) - a deep-research skill with discipline plugins

VanishingPoint takes a question (or a project), searches the literature and the code through a date-bounded gateway,
triangulates, stops on saturation, writes a report in argued prose with a numbered bibliography, derives a machine annex
from it, then verifies the claims that carry a decision in a separate, fresh-context call. Then it stops. It writes no
code and tracks no project. Disciplines are text plugins (`plugins/<discipline>.md`): cs-ai, code, finance, biology, law,
plus a template to add one.

**This repository is the product and the source of truth.** It is what a user installs; nothing else is needed.
The benches that measured it are not part of this repository and are not required to use the skill.

Status: v0.7.0, research preview. Measured on small private benches (3 to 50 cases); no public benchmark yet; see
"What is measured, what is not" below and CHANGELOG.md.

## In two minutes

- **You give**: a question and, optionally, a date T ("what was known before T").
- **It does**: 3 to 5 searches through a gateway that only returns documents dated before T (arXiv, OpenAlex, Crossref,
  PubMed, Europe PMC, OpenReview, code hosts... no key required), stops on saturation, writes the report, then a separate
  fresh-context call re-reads the sources and checks the claims that carry a decision.
- **You get**, in one directory: `REPORT.md` / `REPORT.html` (eight sections, numbered bibliography, each checked claim
  shown with the exact source passage), `card.json` / `result.json` / `verdicts.json` (machine annex and verdicts:
  FOUND, DISTORTED, ABSENT, INVALID, SOURCE-UNAVAILABLE, UNVERIFIED), `studies.csv` and `references.bib` / `.ris`.
- **It costs**: about 2.1 to 2.6 USD of model usage per academic question on Claude Code (10 questions measured on
  2026-11-08, Sonnet orchestrator and searchers, verification included), about 2 to 4.5 USD per law question, more with
  the optional full-text verification (one long-legal-text run reached about 10 USD);
  0 USD metered on a Codex subscription.
- **Use it**: [USAGE.md](USAGE.md) (how to ask, reading the result, plugins, optional modes, keys, costs, troubleshooting).

Rebound is an optional creative aid with no guarantee ([frontier/SKILL.md](frontier/SKILL.md)), used only on explicit request and opened with the disclaimer from `frontier/tools/disclaimer.py`; its proposals and test plans are judged by models, not measured. Cards may include executed test results.

## Installation

Requirements: Python >= 3.9 (standard library only, no `pip install`; `pytest` is optional), `git` (code plugin), and one agent host:
Claude Code CLI or Codex CLI. Network access for the gateway (arXiv, OpenAlex, Crossref, Europe PMC, PubMed, Sourcegraph,
deps.dev, Hugging Face Papers, Software Heritage); every API key is optional (KEYS.md).

### Claude Code

Clone the repository straight into the skills directory (git creates the missing parent directories), user-wide or
for one project:

```
git clone https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill.git ~/.claude/skills/vanishingpoint            # user-wide
git clone https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill.git <project>/.claude/skills/vanishingpoint    # one project
```

Update: `git -C ~/.claude/skills/vanishingpoint pull` (or `git -C <project>/.claude/skills/vanishingpoint pull`).

### First run

```
python3 -I ~/.claude/skills/vanishingpoint/tools/check_keys.py --plugin cs-ai     # offline: which sources are active, which keys are missing
python3 -I ~/.claude/skills/vanishingpoint/tools/setup_keys.py contact            # recommended: your contact e-mail (Unpaywall, SEC EDGAR, polite Crossref)
python3 -I ~/.claude/skills/vanishingpoint/tools/auto_update.py --setup           # "Update VanishingPoint automatically? [Y/n]" (asked once)
```

Automatic update (off unless you answer yes, or set `update.auto` in `tools/config.json`): at the start of a run,
at most once a day, `tools/check_keys.py --announce` looks up the latest release tag `vX.Y.Z` of the public repository
(`git ls-remote`, no token, nothing sent; never `main`). If it is higher than the `version` of `.claude-plugin/plugin.json`
and the option is on, it fetches that tag and fast-forwards the clone to it (git hooks disabled, no script run), then prints
one line, for instance `VanishingPoint updated 0.6.6 -> 0.6.7 (takes effect at the next run)`. It never merges or rewrites:
with modified tracked files, a diverged branch, a copy that is not its own git clone, `VP_OFFLINE=1`, or a network error,
it changes nothing and prints at most `VanishingPoint 0.6.7 available (installed 0.6.6): git -C <dir> pull`. With the option
off you get that notice line only (`update.notify: false` silences it). Your answer is stored in `~/.config/vp/update.json`,
the daily timestamp in `~/.config/vp/update-state.json`; settings in `tools/config.json` `update`.

Then open `claude` in an empty directory and ask, for instance: "Use the vanishingpoint skill. T = 2026-10-27. What is the
state of the art on speculative decoding for LLM inference? Work in the current directory." (Codex: same lines with
`~/.codex/skills/vanishingpoint`; every key, and the contact, stays optional.)

Claude Code loads `SKILL.md` through its YAML header (`name: vanishingpoint`) and triggers it on the phrases of the
`description` line, or when you type `/vanishingpoint`. Sub-agents (searchers, annex, verifier) use the Agent tool with
the search model (`sonnet` by default; `VP_SEARCH_MODEL` or `tools/config.json` `search_model`).

Interactive session: open `claude` in the working directory and ask the question (the skill triggers on its description, or type `/vanishingpoint`). Non-interactive runs (`claude -p`): background sub-agents are killed after an idle delay, so searchers die and `result.json` is never written; launch for instance:

```
CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 claude -p --model opus --max-budget-usd 8 \
  --permission-mode dontAsk --allowedTools "Bash(python3 -I $SKILL/tools/*)" Read Write Agent Glob Grep Skill \
  "Use the vanishingpoint skill. T = 2026-10-27. <your question>. Work in the current directory."
```

### Install as a Claude Code plugin

The repository is also a Claude Code plugin marketplace (`.claude-plugin/marketplace.json` and `.claude-plugin/plugin.json`
at the root; the plugin is the repository itself, loaded as a single skill). In a Claude Code session:

```
/plugin marketplace add ManuelConejo/VanishingPoint-DeepResearch-Skill
/plugin install vanishingpoint@vanishingpoint-deepresearch
```

The skill is then `/vanishingpoint:vanishingpoint` and triggers on its description as before. Update:
`claude plugin marketplace update vanishingpoint-deepresearch`, then `claude plugin update vanishingpoint@vanishingpoint-deepresearch`
(the plugin follows the `version` of `plugin.json`). The plugin copy lives in Claude Code's plugin directory, not in
`~/.claude/skills/`: for the First run commands, use the path that `claude plugin list` prints, or ask Claude to run
`tools/check_keys.py` and `tools/setup_keys.py contact` from the skill directory. VanishingPoint's own automatic update
does not touch a plugin copy (it only prints the notice line); Claude Code's `/plugin` menu has its own auto-update
setting for marketplaces, which you may turn on there (its exact behaviour depends on your Claude Code version). Install it either as a plugin or as a
cloned skill, not both (two copies of the same skill would compete). The clone above stays the simplest way.

### Codex CLI

Codex CLI (checked with codex-cli 0.160.1) discovers skills in `~/.codex/skills/<name>/SKILL.md` (user-wide) and in
`<project>/.agents/skills/<name>/SKILL.md` (one project); the YAML header (`name`, `description`) is read as for Claude Code:

```
git clone https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill.git ~/.codex/skills/vanishingpoint             # user-wide
git clone https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill.git <project>/.agents/skills/vanishingpoint    # one project
```

Update: `git -C ~/.codex/skills/vanishingpoint pull`.

Codex has no sub-agents: the agent runs the 3 to 5 searches itself, in sequence, writing the same `searches/<n>.md` files,
and does the annex and the verification as separate steps (or as `codex exec` sub-processes when the host allows it).
Export `VP_HOST=openai` in the shell that launches Codex (`export VP_HOST=openai`, or put it in a profile) so that the tools that call a model (`tools/verifier.py`, `tools/whole_reading.py`) use the
`codex exec` profile of `tools/config.json` instead of `claude -p`. When a profile's CLI is not on the PATH of the shell that runs
the tools, `VP_MODEL_BIN_OPENAI` / `VP_MODEL_BIN_CLAUDE` give the path of the executable (the profile's arguments are kept). The gateway needs network access: Codex's sandbox blocks the network by default, interactive or not; launch with
`codex -c sandbox_workspace_write.network_access=true` (interactive) or `codex exec -s workspace-write -c sandbox_workspace_write.network_access=true`
(or set it in `~/.codex/config.toml`), otherwise every gateway call fails with a transport error. The Codex sandbox (bubblewrap) needs unprivileged user namespaces: in a
container that forbids them, every shell command fails with "bwrap: No permissions to create a new namespace" before Python
starts; fix the host (enable user namespaces), do not bypass the sandbox. The verifier detects this case (`tools/verifier.py` under
`VP_HOST=openai`): instead of returning every claim as UNVERIFIED silently, it stops after the first failed call, writes
`host_problem` in `verdicts.json` and in `state/verifier.json`, prints the reason on stderr and exits with code 3. Fallback, in this
order: enable unprivileged user namespaces on the host; or run the verification step with the Claude Code profile when the `claude`
CLI is installed (`--host claude`, or `VP_HOST=claude` for that command only); or verify without script as SKILL.md section 7
describes (sources re-read with the gateway's `read`), the claims left unverified being flagged in the methodology appendix. Tell the agent to read SKILL.md with its file reader: `tools/` holds
only the scripts listed below, there is no file-reading script. If your Codex version does not list the skill (ask it "which skills are
available?"), add to the project's `AGENTS.md` the block below, which points to the file:

```
## VanishingPoint
For deep research questions ("state of the art", "what does this paper say", "does this repository have anything we
could take"), read and apply `<path to the skill>/SKILL.md` in full (for instance `~/.codex/skills/vanishingpoint/SKILL.md`
or `.agents/skills/vanishingpoint/SKILL.md`), then the plugin it selects.
```

## Step by step

Set once, in the shell you use: `export SKILL=~/.claude/skills/vanishingpoint` (or `~/.codex/skills/vanishingpoint`);
every command below uses it.

1. Create a working directory for the question (one directory per question) and open the agent there.
2. Optional, once: `python3 -I "$SKILL/tools/check_keys.py"` (with `SKILL=~/.claude/skills/vanishingpoint` or `~/.codex/skills/vanishingpoint`: the tools live in the skill directory, not in the working directory) prints, per plugin, the sources that are active, degraded or skipped
   for lack of a key, with the link to obtain each key (never a value). To install one: `python3 -I "$SKILL/tools/setup_keys.py" <NAME>`
   (for instance `contact`, `piste` or `openalex`; without a name it lists the keys and asks): hidden input, saved, then checked live,
   one plain verdict line per source. Manual method (secondary): KEYS.md, files in `~/.config/vp/`.
3. Ask the question, with the date T if it is not today, for instance:
   "Use the vanishingpoint skill. T = 2026-10-27. What does arXiv:2610.17471 say and what would it be useful for to a
   tool that splits plans into tasks? Work in the current directory."
4. The skill writes, in the working directory: `scope.md` (framing, angles, waves), `searches/<n>.md` (one per searcher,
   with receipts), `REPORT.md` (the report), `card.json` and `result.json` (machine annex), `verdicts.json` and
   `sources/<key>/source.txt` (verification), `run.json` (header derived from the gateway journal), `state/` (gateway journal,
   receipts without URL nor key). The code plugin adds `capsule.md` (input) and `mechanisms.json` (output).
5. Check before using the report: `python3 -I "$SKILL/tools/validate_card.py" <dir> --header` (14 numbered mechanical checks, the 13th: end steps run by `finish_run.py` below, the 14th: no cross-source statement on a single `[n]`; `OK`
   = valid; without `state/journal.jsonl` the header is left as it is). A report that keeps ABSENT or INVALID claims unhandled is not delivered as valid.
6. Export: `python3 -I "$SKILL/tools/export_report.py" <dir> [--pdf] [--open]` writes `REPORT.html` (one self-contained page, prints to PDF from any browser) and, with `--pdf`, `REPORT.pdf` through WeasyPrint, Chromium, wkhtmltopdf or pandoc when one is installed (nothing is installed, no network). Then `python3 -I "$SKILL/tools/export_data.py" <dir>` writes `studies.csv` (one row per study, criteria and verification counts) and `references.bib` / `.ris` / `.json` (CSL-JSON) for reference managers.

All end steps in one command (SKILL.md section 8; `validate_card.py` run alone refuses a run whose end steps did not run on the current files, check 13, receipt `state/finish_run.json`): `python3 -I "$SKILL/tools/finish_run.py" <dir> [--T YYYY-MM-DD] [--plugin plugins/law.md] [--offline] [--rw-csv FILE] [--json] [--prisma] [--followups] [--prior-art]` runs `validate_card.py --header`, `validate_result.py`, the mechanical retraction check of the plugins (Crossref `updated-by` / `update-to`, Retraction Watch entries; `retractions.json`, `unknown` never turned into clean), `law_checks.py` for a law run, `export_report.py --pdf --open` and `export_data.py`; each step reports ok / problems / skipped and never stops the others; exit 0 only when validation passed; the produced paths are printed.

In the conversation (v0.6.0; both steps below are prepared by a tool, no model call):

- **Follow-up.** "Dig into point 3", "and for France?" after a delivered run: a short complementary run in `<dir>/followups/<n>/`
  (`tools/followup.py`: same T and plugins, the parent's gateway cache and the sources already read reused, 1 to 3 angles the parent
  did not cover), verified like any run; `finish_run.py` on it delivers `<dir>/FOLLOWUP-<n>.md` / `.html` / `.pdf`; the main report is
  never modified. Measured once (v0.6.0 trials): all criteria met, about 1.5 USD with a Sonnet orchestrator, verification included.
- **Resume.** "Resume the research in <dir>": `tools/resume.py` names the step to resume (frame, search, complete, write, annex, verify,
  apply, deliver) from the files present and what is missing; the run continues with the same T, plugins and gateway counter, nothing
  already written is redone. Measured once (v0.6.0 trials): all criteria met, at the cost of the reference run.

Progress: on Claude Code, a `PostToolUse` hook declared in the header of `SKILL.md` runs `tools/progress.py --hook` after
each tool call of the orchestrator and shows one line when the run reaches a new step (framing, searches, report, verification,
end), for instance `PostToolUse:Bash says: VP: framing done, 5 research angles, T = 2024-03-01.`; the model does not copy it
(Claude Code folds tool output, so a line printed by a tool alone is not seen). The hook looks for the skill in the plugin
directory, `<project>/.claude/skills/vanishingpoint` and `~/.claude/skills/vanishingpoint`; elsewhere it does nothing. Codex: no
progress line. `tools/progress.py <dir>` prints the same line by hand. `tools/report_lang.py` gives the
eight section titles in English, French, Spanish, German (since v0.6.3 the skill uses it to write the report in the language of
the question). Each prints its usage with `--help`. Since v0.6.6 the skill itself uses `tools/new_run.py` (a new working directory
named after the question) and `tools/parse_date.py` (a date in words in the question -> T).

Update of a previous run (living review): ask "update my review of <dir>"; the skill reruns the question at today's T in a new directory, then `python3 -I "$SKILL/tools/living_diff.py" <old dir> <new dir>` writes `UPDATE.md` and `update.json` (what changed since the old T); neither report is edited by the tool.

Manual gateway test (no agent, no key, needs network; run from anywhere, `SKILL` as above):

```
python3 -I "$SKILL/tools/gateway.py" --plugin "$SKILL/plugins/cs-ai.md" --T 2026-10-26 --run try --state /tmp/vp-state sources
python3 -I "$SKILL/tools/gateway.py" --plugin "$SKILL/plugins/cs-ai.md" --T 2026-10-26 --run try --state /tmp/vp-state search-crossref "retrieval augmented generation" --n 5
python3 -I "$SKILL/tools/gateway.py" --T 2026-10-26 --run try --state /tmp/vp-state read arxiv:1706.03762
```

## Keys (optional) and access policy

- KEYS.md: every key is optional; without one, the source is skipped or degraded with a receipt, never "nothing found".
  Install and check one: `python3 -I "$SKILL/tools/setup_keys.py" <NAME>` (`--check`, `--remove`). Manual method: environment variable
  `NAME`, else the file `~/.config/vp/<name in lowercase>.key` (the resolution order). No value is ever printed or logged.
- ACCESS-POLICY.md: three levels (documented API; public pages even under robots.txt with a declared user agent, cadence
  and cache; never a reserved access, a captcha bypass or a service whose terms forbid automation). Set `VP_CONTACT` to a
  team or project address for the user agent, never a personal one: `python3 -I tools/setup_keys.py contact` writes it to
  `~/.config/vp/vp_contact.key` (0600) after checking its form; it unlocks Unpaywall and SEC EDGAR and identifies the skill
  politely to Crossref and public pages. The address is sent to the providers in the identification header.

## Modes

| Mode | How to switch it on | What it does | Cost |
|---|---|---|---|
| standard (default) | nothing | the whole method; verification of what carries a decision, one pass | about 2.1-2.6 USD per academic question; about 6-7 USD per code study with the whole reading |
| audit | `VP_MODE=audit`, or `~/.config/vp/mode` containing `audit`, or "audit mode" in the question | exhaustive card (every atomic claim), verification by batches at fresh context, corrections re-verified once | about 2 times the standard mode (1.8x on 6 law questions, 1.9x on 3 academic questions; code not measured) (measured: -6.7 points of false claims) |
| contradictor (every plugin) | `VP_CONTRADICTORS` or `~/.config/vp/contradictors` = one or more of `openai[:<model>]` (Codex CLI), `claude[:<model>]` (`claude -p`), `<provider>:<model>` (any OpenAI-compatible API of `tools/config.json`: `openrouter`, `gemini`, `openai-api`, `mistral`, `ollama`, or yours); no model name is fixed in the skill | after the report (code plugin), or after the verification against the source texts the verifier read (other plugins), a model of another family tries to prove it wrong (false or too-strong statements, missing angles); what survives a mechanical check and a fresh-context reread is annotated or added by the orchestrator; the tool never edits the report | 0 USD for the Codex CLI on a subscription, about 0.26 USD per call through an API, + about 0.6 USD of rereads per report (measured on 6 code cases with three models of 2026-10-27); other plugins: about 0.75 USD of rereads per report (measured on 6 biology, cs-ai and law reports, 2026-10-29: Codex 20 true detections against 4 added errors, Kimi 15 against 4; finance, other models, providers and `claude` as contradictor not measured) |
| prior art | ask "prior art?", "has this already been done?" | the idea is cut into essential elements; `PRIOR-ART.md` answers Exists / Partially / Not found, decided by code from the verified claims (no `REPORT.md`) | same engine and verifier; answer rule not measured |
| PRISMA / follow-ups | ask for a PRISMA flow diagram or follow-up questions | `PRISMA.md` / `.svg` and `FOLLOWUPS.md`, derived by code from the run (`finish_run.py --prisma --followups`), appended to `REPORT.html` | no model or gateway call |

`tools/check_keys.py` prints the active mode at the start of a run; the report's Methodology Appendix states it. The law
plugin recommends audit mode for binding conclusions; it never switches it on by itself.

### Code study: which mode to use

The code plugin has two ways in. In **Y given** you name the repository (or several) and VP reads it at a commit; in **need only**
you describe the need and VP looks for the candidate repositories itself ("what would Y bring to X").

Measured on 2026-11-01 (small private benches; the reference is what the projects actually did):
- Finding candidates: on dated cases later than the model's own knowledge, VP in **need only** did not find the candidate
  repositories better than the model alone, at a much higher cost.
- State-of-the-art brief before planning: on 12 real performance tasks from open-source Python projects, an LLM planner given a
  VP state-of-the-art brief did not plan better than the same planner simply asked to look for the state of the art
  (1 win, 1 loss, 10 ties).
- **Y given** report before planning: on 11 real cases where a project adopted code or a mechanism from another repository in
  2026, an LLM planner given the VP report on Y did not plan better than the same planner allowed to read Y itself (1 win,
  3 losses, 7 ties), for more than ten times the cost per case. The bench does separate plans: a planner given a short note
  written from the adopted change beat the plain planner 7 wins to 0.

Limits: 11 and 12 cases; the reference is what was adopted, so sound advice the author did not follow counts as a loss (in one
case VP advised against copying GPL code into an MIT project; the author copied it).

Recommended use:
- To plan a code change, give the planner access to the candidate repositories (named by you or proposed by the model); a VP
  report did not improve the plan.
- Use the code plugin (**Y given**) when you want a verified report for a human reader: `file:line@SHA` references checked
  mechanically, repository facts checked (licence, dates, existence of the cited files), and a licence review of what may be
  copied.
- Treat a **need only** candidate list as a lead to check, not a better search.

## What the skill delivers

`REPORT.md` has exactly eight sections: Executive Summary (200-400 words), Introduction, Main Analysis (4 to 8 findings,
each argued in four steps: what the sources establish, what contradicts it, consequence, verdict), Synthesis & Insights,
Limitations & Caveats, Recommendations, Bibliography (numbered `[n]`, one line per document with its identifier and the
basis read and the canonical public URL when configured in `tools/config.json`), Methodology Appendix (process, "Source coverage" block, verification statuses, cost, mode). The annex gives
`card.json` (the claims checked, one per `criteria` field, per figure of the summary and per verdict) and `result.json`
(the studies with six criteria fields, saturation, calls used, verification rule). The code plugin adds `mechanisms.json`
(ten fields per mechanism: Y side `file:line@SHA`, target seam in X, GO / WATCH / NO-GO, what not to take, licence).
See `examples/capsule-template.md` (and its `.json` twin) for the shape of a context capsule.

## Costs measured

- Standard mode, academic question (cs-ai, biology, finance): about 2.1 to 2.6 USD with a Sonnet orchestrator and Sonnet
  searchers (Claude Code, 10 questions, 2026-11-08); an earlier version cost about 2x the reference deep-research method
  for a comparable result (one bench, October 2026).
- Standard mode, code study with the whole reading before verdicts: about 7 USD (the whole reading alone: 1.3 to 2.6 USD,
  65-290 k input tokens, counted apart in `state/whole-reading/receipt.json`).
- Audit mode: about 2 times the standard mode: 1.8x on 6 law questions (2026-11-03) and 1.9x on 3 academic questions (the
  exhaustive and standard variants of October 2026 on the same questions, 42.2 against 22.1 USD); code not measured. The
  former "6 to 7 times" was the cost of the exhaustive variant against the reference method, not against the standard mode.
- Contradictor option (code plugin): 0 USD for the Codex CLI on a subscription (the natural contradictor on a Claude Code host),
  about 0.26 USD per call through an API (OpenRouter, 2026-10-27), plus about 0.6 USD of fresh-context rereads per report
  (`contradictor.json` carries the figures, and says when a provider does not report its cost).
- Contradictor option (other plugins, general mode): 0 USD for the Codex CLI, 0.03 to 0.14 USD per API call, about 0.75 USD
  of match call and rereads per report (6 reports of biology, cs-ai and law, 2026-10-29: 4.88 USD for 12 contradictor runs).
- Codex CLI on a subscription: 0 USD per run on the metered side; the same number of gateway calls.
- User budget ("Budget 2 USD"): it covers the whole run, verification included; `tools/cost.py` reserves a quarter for the
  verifier and caps the gateway calls, expensive options off (3 Sonnet runs at 2 USD: 1.43 to 1.85 USD).

## Limits, measured honestly

1. The skill does not find more than the reference deep-research method it rewrites: comparable recall and F1 (one bench of 9 questions, classed inconclusive for incomplete data)
   (10 questions, same grader); the owner preferred the reference reports 5/5 blind for readability.
2. Its value is elsewhere: the whole reading before verdicts (exclusive verified findings in 5 of 6 code cases), the
   downstream verification (-4.2 points of false claims at equal recall on 50 questions) and the discipline plugins
   (sources, biases, verification rules); the two reports were judged equally safe for a downstream reader (0 false
   reference propagated).
3. It cost about 2x the reference method in standard mode on an earlier version; the form (eight sections rewritten after verification) is
   most of that cost.
4. On code, no variant beat a plain model on the "what would Y bring to X" task on our benches; finding candidate
   repositories ("need only") did not do better than the model alone, and neither a state-of-the-art brief nor a "Y given"
   report improved the plan of an LLM planner (see "Code study: which mode to use"). The code plugin is kept for its capsule,
   its seams, the whole reading, the verified references and the checked repository facts, not as a better finder or planner.
5. Sources without an API (level 2 pages) are declared in the plugins but not wired in the gateway;
   many "not wired" engines are listed as such in the `sources` output.

The figures above come from small benches (3 to 50 cases each) run by the authors; the benches, protocols and raw
traces are not part of this repository.

## What is measured, what is not

Measured (private benches, small n, judged by models of other families and by the author):
- downstream verification: -4.2 points of false claims at equal recall (50 questions);
- recall comparable to the reference deep-research method it rewrites (9 questions, inconclusive: incomplete data); about 2x its cost on an earlier version;
- against the same model with web search, on 10 systematic reviews of 2026: about twice the recall of a plain web search and
  six times fewer invented references; against a web search pushed to exhaustion, lower recall but about three times fewer
  invented references (section "Academic research against web search" below);
- whole reading before verdicts on code: exclusive verified findings in 5 of 6 code cases;
- contradictor option: 6 code cases, three models of 2026-10-27;
- every tool: an offline test suite (standard library only), run before each release; it is kept in the development tree and not shipped here, to keep the repository minimal.

Not measured or not verified:
- no public benchmark: the figures above cannot be reproduced from this repository yet;
- Judilibre and Legifrance (PISTE) are verified on the live service (2026-11-03 and 2026-11-04: searches, reads by identifier,
  a 12-question run); the optional PISTE broker only with one live search per API;
- the verifier's claim windows are tested offline; their catch rate and cost with a model are not measured;
- `claude` as contradictor, and other models or providers than those listed;
- engines listed "not wired" by `sources` are declared only.

## Academic research against web search

Private bench of 2026-11-08, protocol and decision rule frozen before the runs; not reproducible from this repository.

- **Task**: 10 systematic reviews published in 2026 (4 Cochrane reviews, 3 computer science, criminology, educational psychology,
  physical education), new to our benches. Each arm gets the review's question and a date T before the review's search date, and
  returns a list of studies; the reference is the list of studies the review included, matched mechanically by DOI, PMID, arXiv id
  or normalised title.
- **Arms**: the same model with the host's web search and a plain "deep research" instruction, against VP in standard mode.
  Reading the reference review was forbidden and checked in the traces: no confirmed leak.
- **Result**: mean recall 39 % for VP against 20 % for web search (+19.5 points; bootstrap 95 % interval +9 to +30); VP ahead on
  7 questions, behind on none, 3 ties. Invented or mismatched references: 6.5 % of VP's checkable entries against 40 % for web
  search. Cost about 2.4 USD and 10 minutes per question for VP, 0.11 USD and 30 seconds for web search.
- **Limits**: 10 questions, one run each. The web-search arm searched little (about 4 searches of the 30 allowed): this measures
  the model as it behaves with a simple instruction, not a web agent pushed to exhaust its budget. The scorer counts an entry
  with a right identifier but a descriptive title as invented, which mostly lowers VP's figures.
- **Second web arm, pushed to exhaustion** (same day, rule added before its runs): same model, instructed to run at least 20
  web searches, query several databases, follow references and stop only at saturation, with the same budget cap as VP. It ran
  about 58 searches per question. Mean recall 49 % against 39 % for VP (VP ahead on 3 questions, behind on 7; bootstrap 95 %
  interval of VP minus this arm -24 to +2 points); invented or mismatched references 17.6 % against 6.5 % for VP; cost about
  1.2 USD per question against 2.4 USD. By the rule fixed before the runs this is classed as worse for VP (-10.0 points against
  a -10 threshold); with the two known scoring defects corrected for every arm the gap shrinks to about -2 points.
- **Reading**: against a web search that really searches, VP's measured advantage is the reliability of its references, not
  their number.

## Law: what is measured

Small private benches of 2026-11-03 on French law; not reproducible from this repository.

- **Rules changed after the model's knowledge cut-off** (12 questions): a model with a plain web search gave 83 % of answers
  correct and sourced; VP without the PISTE keys 0 %: without them it can read neither the Journal officiel nor the codes.
  Re-run on 2026-11-04 with the PISTE keys (Légifrance and Judilibre): VP 8 of 12 against 10 of 12 for the model with web
  search, at about 25 times the cost; the rule fixed before the run classifies this as worse than web search.
- **Recent case law** (12 questions): the model with web search and VP with Judilibre tied, 8 of 12 correct and anchored in a
  real decision each, no invented decision; VP cost about 20 times more. On real analysis questions, VP sometimes found a key
  decision that the web search had missed.
- **Audit mode against a contradictor** (6 questions): audit mode verified 97 % of the claims (73 % in standard mode) but did not
  reduce the errors that a contradictor of another model family found (10 against 10), so audit mode stays optional. The
  contradictor finds over-generalisations that a sentence-by-sentence verification does not see.
- **`tools/check_decisions.py`** (no model; Judilibre through the gateway, PISTE pair required): on 73 citations of decisions in
  LLM answers, no false alarm on the real decisions; it flagged one court-of-appeal decision that could not be found and two
  attribution errors. Usage: `python3 -I tools/check_decisions.py ANSWER.md [--T YYYY-MM-DD] [--support]`.

Recommendation: for a question of French law, a model with web search, then `tools/check_decisions.py` on its answer; VP with a
contradictor for a question that commits you. Limits: small samples; Judilibre does not hold every court-of-appeal decision (a
`not_found` there is a lead to check, not proof of invention).

## Adding a plugin

One file `plugins/<discipline>.md`, four fixed sections in this order and under these exact titles: `## Sources`, `## Discipline
biases`, `## Output format`, `## Verification rules` (copy `plugins/_TEMPLATE.md`); the engine reads it as is, there is no registry.
The gateway reads, in the Sources section, a fenced block:

````
```sources
engines: openalex, crossref, arxiv     # wired engines: pubmed, europepmc, crossref, openalex, arxiv, clinicaltrials, biorxiv, medrxiv, dblp, econbiz, dbnomics, fred (FRED_API_KEY), edgar (VP_CONTACT e-mail), opencitations, unpaywall (VP_CONTACT e-mail), datacite ; law: eurlex, administrative-justice, hal, theses-fr, hudoc, hudoc-feed, europarl, isidore, judilibre, legifrance (PISTE pair) ; ai: openreview, zenodo, hal-info, hf-models, hf-datasets, standards, proceedings, lacuna (optional index lane, ML/AI only; generated leads only with --generated, never citable) ; web archive: wayback (Internet Archive, last capture of a page URL before T; id wayback:<url>) ; code, versions, paper-code, provenance, osv, ecosyste.ms, github-advisory
since: 2015                            # optional lower bound (year)
cap: 60                                # optional safety cap on calls
keys: OPENALEX_KEY                     # optional keys, resolved as in KEYS.md, never required
useful_when: openalex=broad searches, citation chaining   # per free-key source: read by check_keys.py --suggest
access: openalex=api, crossref=api     # api | page | browser | tos_forbidden | technical_block (ACCESS-POLICY.md)
disabled: ssrn=tos_forbidden           # listed, never called, with the reason
```
````

An engine declared but not wired is listed `not_wired` by `sources` and refused with a receipt. Several plugins: union of
the engines, lowest cap, oldest lower bound. The rest of the section is text for the engine and the searchers.

## Adding a source

One source = one file `tools/sources/<name>.py` (copy `tools/sources/_TEMPLATE.py`): its `SOURCE` declaration (engine, identifier
prefix, hosts and pacing, access level, terms, date-barrier notes, optional key) and its `search` / `read` functions. Everything else
(gateway engines and routing, `check_keys.py`, `setup_keys.py`, validators, exports) is derived from the registry. Your own sources
can live in `~/.config/vp/sources/` (loaded with `VP_USER_SOURCES=1`). Rules, barrier and keys: [CONTRIBUTING.md](CONTRIBUTING.md).

## Layout

```
SKILL.md            the engine (one file, read by the host)        plugins/     cs-ai, code, finance, biology, law, _TEMPLATE
tools/gateway.py    date-bounded documentary access (sources: tools/sources/, one file each)   tools/verifier.py (+ verifier/ROLE.md, citation_check.py, fetch_fulltext.py, windows.py)
tools/check_keys.py keys and mode (setup_keys.py: install + live check; auto_update.py: daily release check) tools/validate_card.py, validate_result.py   mechanical checks
tools/finish_run.py all end steps in one command (checks, retractions, law checks, exports; SKILL.md section 8; --summary optional)
tools/followup.py, resume.py   follow-up in the conversation, resuming an interrupted run (v0.6.0)
tools/export_report.py, export_data.py, passages.py, living_diff.py, law_checks.py   exports, cited passages, living review, legal rules
tools/check_decisions.py   French court decisions cited in any text, checked on Judilibre (command-line tool, not used by the skill by default)
tools/code_capsule.py, code_sources.py (library), condense_repo.py, whole_reading.py, contradictor.py   code plugin tools (capsule, Y condensation, whole reading); contradictor (every plugin)
tools/prior_art.py, prisma.py, followups.py   optional sections of SKILL.md (prior art, PRISMA flow diagram and PRISMA-S search report, follow-up questions)
tools/evidence_bank.py, contradictions.py   command-line tools, not used by the skill by default; progress.py (run by the SKILL.md hook on Claude Code), report_lang.py, new_run.py, parse_date.py, summary.py (finish_run.py --summary), cost.py (budget): used by the skill
tools/config.json   caps, models, host command profiles             examples/  KEYS.md  ACCESS-POLICY.md  CONTRIBUTING.md  CHANGELOG.md  USAGE.md  LICENSE  NOTICE
.claude-plugin/     plugin.json + marketplace.json: the repository as a Claude Code plugin (the skill directory needs neither)
```

Batch candidate reading uses `tools/read_candidates.py`, the `candidate_reading`
configuration block, and `state/candidate_reading.md` / `state/candidate_reading.json`.
Existing `read` journal receipts still deduplicate candidates, including
receipts using the former pool and engine names; `read-batch` receipts alone do not. The administrative
courts engine is `administrative-justice` (`search-administrative-justice`); the
upstream service domain and request fields keep their required spelling.

The optional [mechanism survey](mechanisms/SKILL.md) follows the compact
method: memory first, open code by family and tests, full-source correction and
two-pass verification, then scored ranking. Only explicit mechanism research
activates it. For a problem to solve, its [Gap Chase](mechanisms/GAP-CHASE.md)
option follows cited failures through shorter research rounds, with a private
spontaneous baseline and contestation before each search. One model suffices;
another family is recommended. One session ledger reserves proof and delivery before discovery; fidelity verification and utility scoring are separate. Page and gateway routes share host pacing and attempt receipts. Budgets are declared before work, sources are
fetched on demand without requiring API keys, and studied code is never executed.
Evidence is limited to one comparison topic and one problem; general performance
and the option's default thresholds are unmeasured.

## Attribution

The method is a rewrite, in the authors' own words, inspired by existing deep-research skills; none of their text,
prompts or templates is copied. The tools are original code
(Python standard library only); no third-party code is copied (the repository-condensation idea owes something to
Aider's repository map, as an idea only).

## License

Apache License 2.0; see LICENSE and NOTICE. The reports the skill produces are research aids, not legal, financial or
medical advice; every claim they contain must be read with its verification status.
