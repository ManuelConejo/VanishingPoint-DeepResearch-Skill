#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""End of a run in one command (SKILL.md section 8, plus the shared retraction rule of the plugins). Standard library, no model.
Usage: finish_run.py RUN_DIR [--T YYYY-MM-DD] [--plugin plugins/law.md ...] [--offline] [--rw-csv FILE] [--json]
                     [--prisma] [--followups] [--prior-art] [--summary [--cost-usd USD]]
Optional steps (never by default; SKILL.md, optional sections): --prisma writes PRISMA.md / PRISMA.svg / prisma.json (tools/prisma.py) and
appends the diagram to REPORT.html; --followups writes FOLLOWUPS.md / followups.json (tools/followups.py) and appends them to REPORT.html;
--prior-art ("Prior art?" mode) first writes PRIOR-ART.md (tools/prior_art.py), then validates with validate_card.py --prior-art and skips
validate_result (no result.json in that mode).
Runs, in this order, each step whatever the others gave (status ok | problems | skipped, with the reason):
  1 validate_card.py DIR --header (--header skipped without state/journal.jsonl)   2 validate_result.py DIR/result.json
  3 retraction check (below; writes DIR/retractions.json)   4 law_checks.py DIR (only when a law plugin is used: --plugin, else scope.md)
  4b code plugin only (--plugin code, else scope.md, capsule or mechanisms.json): tools/check_code_refs.py DIR (code references: repository,
  commit, file, lines, snippets, licence at the commit -> DIR/code-refs.json) and tools/check_code_facts.py DIR [--T] (licence, archived, last
  commit, pushed_at, OSV advisories -> DIR/code-facts.json), --offline passed on (references unchecked, facts UNCHECKABLE: network); then the
  mechanical caps of the GO verdicts of mechanisms.json (rule 2 licence not confirmed, rule 3 seam missing, scope missing; capsule not
  reviewed as a label) -> DIR/code-guards.json. Labels only, never blocking, the run files are not rewritten.
  5 export_report.py DIR --pdf --open (with the cited passages under each bibliography entry)   6 export_data.py DIR (also passages.json,
  PASSAGES.md: tools/passages.py)   7 a follow-up run only (followup.json, tools/followup.py), validation passed: copies REPORT.md / .html / .pdf
  to <parent>/FOLLOWUP-<n>.md / .html / .pdf (never a parent file)   8 --summary only (off by default; command-line tool, not used by the
  skill by default): summary.py DIR [--cost-usd U] writes SUMMARY.md and summary.json after the receipt (the duration ends at its finished_utc)
Exit code 0 only when steps 1 and 2 passed; the paths of the files produced are printed at the end.
Receipt: DIR/state/finish_run.json (fingerprints of REPORT.md, card.json, result.json, verdicts.json taken before the steps, then the steps and
their statuses). `validate_card.py DIR` (check 13, gateway runs) refuses a run without it or whose files changed after it: the run cannot be
delivered clean without this command. The verifier's receipt (DIR/state/verifier.json: full texts attempted / obtained, gateway pool) is
summarised under `verification`, informative.
Retraction check (rule shared by all plugins: "Mechanical retraction check"): for every DOI (including those resolved from PMID) of card.json `sources`, Crossref `/works/<DOI>`
(`updated-by`, and `update-to` when the DOI is itself a notice), then, when the record carries no `updated-by`, the notices pointing to it
(`/works?filter=updates:<DOI>`, their `update-to`). Retraction Watch: the update entries Crossref serves with source `retraction-watch`, and
the CSV `crossref/retraction-watch-data` when given (--rw-csv; columns OriginalPaperDOI, RetractionNature). State per DOI:
retracted | concern | erratum | none (Crossref answered, no notice) | unknown (no answer: offline, network, error); `unknown` is never
turned into `none`. Network through gateway.fetch (polite User-Agent / VP_CONTACT, per-host interval, retries), cache in DIR/state/cache;
--offline: cache only. Current state of the record, not dated at T (a retraction after T still matters for the reader).
Contradictor offer (information only, never an instruction): when no contradictor family is configured (check_keys.contradictors()), the
host profile is not the offer's own family, the offer family's CLI is found (VP_MODEL_COMMAND_<FAMILY>, else config model_command) and the
run has no contradictor.json, one line in the report's language (report_lang msg 'contra_offer') is appended to SUMMARY.md (with --summary)
and printed last; config.json contradictor.offer.enabled = false turns it off. Not in prior-art mode.
Import: finish(dir, T=None, plugins=(), offline=False, rw_csv=None) -> dict ; retractions(dir, offline=False, rw_csv=None) -> dict ;
contradictor_offer(dir) -> str | None."""
import argparse, csv, datetime as dt, hashlib, json, os, pathlib, re, shutil, subprocess, sys, urllib.parse
P = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(P))
import gateway as gw   # noqa: E402  (fetch, _mailto: the gateway's polite HTTP pattern)
import validate_card as vc   # noqa: E402  (fingerprints of the end-step inputs, check 13)
import check_keys as ck   # noqa: E402  (contradictors(): the families configured)
import bibliography_links as BL
import report_lang as rl   # noqa: E402  (of_run, msg: the language of the offer line)

STATE_OF = {'retraction': 'retracted', 'partial_retraction': 'retracted', 'withdrawal': 'retracted', 'removal': 'retracted',
            'expression_of_concern': 'concern', 'erratum': 'erratum', 'correction': 'erratum', 'corrigendum': 'erratum'}
RANK = ['unknown', 'none', 'erratum', 'concern', 'retracted']   # order of severity among answered states (unknown kept apart)
RW_NATURE = {'retraction': 'retraction', 'expression of concern': 'expression_of_concern', 'correction': 'correction'}
DOI = re.compile(r'^10\.\d{4,9}/\S+$')
TIMEOUT = 600


def _norm(doi): return re.sub(r'^(https?://(dx\.)?doi\.org/|doi:)', '', str(doi or '').strip(), flags=re.I).lower()


def _updates(items):
    """Crossref update entries ({DOI, type, source, updated}) -> [{type, doi, source, date}] (the caller keeps those about its DOI)."""
    out = []
    for u in items or []:
        if not isinstance(u, dict): continue
        d = (u.get('updated') or {}).get('date-parts') or [[None]]
        out.append({'type': str(u.get('type') or '').lower(), 'doi': _norm(u.get('DOI')) or None, 'source': u.get('source') or 'crossref',
                    'date': '-'.join(f'{x:02d}' if i else str(x) for i, x in enumerate(d[0] or []) if isinstance(x, int)) or None})
    return out


def _get(url, offline):
    """JSON through gateway.fetch; offline: cache only. None = no answer (the state stays unknown)."""
    if offline:
        c = gw.STATE / 'cache' / hashlib.sha256(url.encode()).hexdigest()   # the gateway's cache key (no headers)
        return json.loads(c.read_bytes()) if c.exists() else None
    return json.loads(gw.fetch(url))


def _rw_rows(path):
    """Retraction Watch CSV -> {doi: [update entries]} (OriginalPaperDOI, RetractionNature, RetractionDate)."""
    out = {}
    with open(path, encoding='utf-8', errors='replace', newline='') as f:
        for r in csv.DictReader(f):
            d = _norm(r.get('OriginalPaperDOI'))
            t = RW_NATURE.get(str(r.get('RetractionNature') or '').strip().lower())
            if d and t: out.setdefault(d, []).append({'type': t, 'doi': None, 'source': 'retraction-watch-csv', 'date': r.get('RetractionDate') or None})
    return out


def check_doi(doi, offline=False, rw=None):
    """One DOI -> {doi, state, updates, retraction_watch, error?}. Never invents: no answer -> unknown."""
    q = urllib.parse.quote(doi, safe='/:;()._-')
    r = {'doi': doi, 'state': 'unknown', 'updates': [], 'retraction_watch': False}
    try:
        w = _get(f'https://api.crossref.org/works/{q}' + gw._mailto('?'), offline)
        if w is None: r['error'] = 'not in cache (offline)'
        else:
            m = w.get('message') or {}
            ups = _updates(m.get('updated-by'))
            if m.get('update-to'): r['is_notice_for'] = [u['doi'] for u in _updates(m.get('update-to'))]
            if 'updated-by' not in m:
                n = _get('https://api.crossref.org/works?rows=50&filter=' + urllib.parse.quote('updates:' + doi, safe=':/') + gw._mailto(), offline)
                if n is None: r['error'] = 'notices not in cache (offline)'
                else:
                    for it in (n.get('message') or {}).get('items') or []:
                        ups += [u for u in _updates(it.get('update-to')) if u['doi'] in (None, doi)]
            r['updates'] = ups
            if 'error' not in r: r['state'] = 'none'
    except Exception as e:   # network, HTTP, JSON: the state stays unknown, with the reason
        r['error'] = f'{type(e).__name__}: {getattr(e, "code", "") or e}'[:200]
    if rw is not None and rw.get(doi): r['updates'] += rw[doi]
    states = [STATE_OF[u['type']] for u in r['updates'] if u['type'] in STATE_OF]
    if states: r['state'] = max(states, key=RANK.index)   # a notice found (Crossref or RW CSV) is a fact even if another call failed
    r['retraction_watch'] = any('retraction-watch' in str(u['source']) for u in r['updates'])
    return r


def check_pmid(pmid, offline, rw):
    """Use PubMed to resolve the identifier, then apply the same Crossref and RW checks."""
    pmid = re.sub('^pmid:', '', str(pmid).strip(), flags=re.I)
    unknown = dict(pmid=pmid, doi=None, state='unknown', updates=[], retraction_watch=False)
    if not re.fullmatch('[0-9]+', pmid): return dict(unknown, error='invalid PMID')
    try:
        data = _get('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&retmode=json&id=' + pmid, offline)
        if data is None: return dict(unknown, error='PubMed summary not in cache (offline)')
        record = data['result'].get(pmid) or {}
        doi = next((_norm(a.get('value')) for a in record.get('articleids', []) if a.get('idtype') == 'doi'), '')
    except Exception as e:
        return dict(unknown, error=f'{type(e).__name__}: PubMed lookup failed')
    if not DOI.match(doi): return dict(unknown, error='no valid DOI from PubMed for PMID ' + pmid)
    return dict(check_doi(doi, offline, rw), pmid=pmid)


def retractions(d, offline=False, rw_csv=None):
    """Every DOI or PMID of card.json -> DIR/retractions.json; {'checked_utc', 'sources': {key: result}, 'summary': {state: n}}."""
    d = pathlib.Path(d); card = json.loads((d / 'card.json').read_text(encoding='utf-8'))
    gw.STATE = d / 'state'
    gw.STOP['api.crossref.org'] = tuple(set(gw.STOP.get('api.crossref.org', ())) | {404})   # DOI unknown to Crossref (DataCite...): no retry, state unknown
    rw = _rw_rows(rw_csv) if rw_csv else None
    res, net_down = {}, False
    for k, s in (card.get('sources') or {}).items():
        fields = s if isinstance(s, dict) else {}
        doi = _norm(fields.get('doi'))
        pmid = fields.get('pmid') or next((v for v in (fields.get('id'), s, k) if str(v).lower().startswith('pmid:')), None)
        if DOI.match(doi): res[k] = check_doi(doi, offline or net_down, rw)
        elif pmid is not None: res[k] = check_pmid(pmid, offline or net_down, rw)
        elif doi: res[k] = dict(doi=doi, state='unknown', updates=[], retraction_watch=False, error='not a DOI')
        else: continue
        if not offline and str(res[k].get('error', '')).startswith('URLError'): net_down = True   # no network: the rest from the cache only
    out = {'checked_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'rule': 'plugins, "Mechanical retraction check"',
           'retraction_watch_csv': bool(rw_csv), 'sources': res, 'summary': {s: sum(r['state'] == s for r in res.values()) for s in RANK}}
    (d / 'retractions.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


def _run(args):
    """A tool of tools/ as `python3 -I`; -> (exit code, output). Never raises."""
    try:
        p = subprocess.run([sys.executable, '-I', str(P / args[0])] + [str(a) for a in args[1:]], capture_output=True, text=True, timeout=TIMEOUT)
        return p.returncode, (p.stdout + p.stderr).strip()
    except Exception as e:
        return 99, f'{type(e).__name__}: {e}'


def _paths(text):
    return [l.split(' (')[0].strip() for l in text.splitlines() if l.strip().startswith('/') and pathlib.Path(l.split(' (')[0].strip()).is_file()]


def law_used(d, plugins):
    if plugins: return any(pathlib.Path(p).stem == 'law' for p in plugins)
    s = d / 'scope.md'
    return s.exists() and bool(re.search(r'\bplugins?\b[^\n.]{0,40}\blaw\b|plugins/law\.md', s.read_text(encoding='utf-8', errors='replace'), re.I))


def code_used(d, plugins):
    """The code plugin is used: --plugin code, else scope.md names plugins/code.md, else the run holds a capsule or a mechanisms.json."""
    if plugins: return any(pathlib.Path(p).stem == 'code' for p in plugins)
    s = d / 'scope.md'
    return (d / 'mechanisms.json').is_file() or (d / 'capsule.json').is_file() or (d / 'capsule.md').is_file() or \
        (s.exists() and bool(re.search(r'plugins/code\.md|\bplugins?\b[^\n.]{0,40}\bcode\b', s.read_text(encoding='utf-8', errors='replace'), re.I)))


GO = re.compile(r'^\W*GO\b')                                                 # a GO verdict (never NO-GO)
X_REF = re.compile(r'(?:local:)?((?:[\w.-]+/)*[\w.-]+):\d+(?:-\d+)?@([0-9a-f]{7,40})')


def code_guards(d, facts, refs):
    """Mechanical caps of the GO verdicts of mechanisms.json (plugins/code.md, verification rules 2 and 3, framing): a GO whose licence is not
    confirmed by check_code_facts (rule 2: SOURCE-UNAVAILABLE, GO not allowed), whose x_seam cites no file:line@SHA or a reference that
    check_code_refs found absent (rule 3: `seam missing`, at most WATCH), or in a run whose scope.md is missing or holds no GO / WATCH / NO-GO
    scale (`scope missing`, GO not allowed). `capsule not reviewed` is reported as a label only (no rule ties it to the verdict). Labels only:
    the files are never rewritten. -> {'labels': [...], 'go': n, 'go_capped': n}."""
    try: mechs = json.loads((d / 'mechanisms.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): return None
    if not isinstance(mechs, list): return None
    run_labels, out = [], []
    scope = d / 'scope.md'
    st = scope.read_text(encoding='utf-8', errors='replace') if scope.exists() else None
    if st is None: run_labels.append('scope missing (no scope.md): GO not allowed')
    elif not any(all(re.search(r'\b' + w + r'\b', l) for w in ('GO', 'WATCH', 'NO-GO')) for l in st.split('\n\n')):
        run_labels.append('scope missing (scope.md holds no GO / WATCH / NO-GO scale): GO not allowed')
    cap = next((d / n for n in ('capsule.md', 'capsule.json') if (d / n).exists()), None)
    if cap and re.search(r'not reviewed|reviewed_by_owner"?\s*:\s*"?(?:no|false)\b', cap.read_text(encoding='utf-8', errors='replace'), re.I):
        run_labels.append('capsule not reviewed (label, plugins/code.md "Context capsule")')
    failed = [(r.get('path'), str(r.get('sha') or '')) for r in (refs or {}).get('refs') or [] if r.get('status') == 'failed' and r.get('path')]
    absent = lambda ref: any(p == ref[0] and (h.startswith(ref[1]) or ref[1].startswith(h)) for p, h in failed)
    for i, m in enumerate(mechs):
        if not isinstance(m, dict) or not GO.match(str(m.get('verdict') or '')): continue
        why = [x for x in run_labels if 'GO not allowed' in x]
        lic = [f for f in (facts or {}).get('facts') or [] if f.get('type') == 'licence' and any(w.endswith(f'mechanisms.json:[{i}].licence') for w in f.get('where') or [])]
        if not facts: why.append('licence not checked (check_code_facts did not run): rule 2, GO not allowed until the licence is read')
        elif not lic: why.append('licence field names no licence check_code_facts can read: rule 2 (SOURCE-UNAVAILABLE), GO not allowed')
        elif not all(f.get('status') == 'CONFIRMED' for f in lic):
            why.append('licence ' + ', '.join(f"{f.get('claimed')} {f.get('status')}" + (f" ({f.get('reason_type')})" if f.get('reason_type') else '') for f in lic)
                       + ': rule 2, GO not allowed')
        seam = str(m.get('x_seam') or '')
        refs_here = [(x.group(1), x.group(2)) for x in X_REF.finditer(seam)]
        if not refs_here: why.append('seam missing (x_seam cites no file:line@SHA): rule 3, at most WATCH')
        elif any(absent(r) for r in refs_here): why.append('seam missing (x_seam reference not found at the SHA by check_code_refs): rule 3, at most WATCH')
        out.append({'mechanism': i, 'name': str(m.get('mechanism') or '')[:80], 'verdict': str(m.get('verdict'))[:40], 'caps': why})
    return {'labels': run_labels, 'go': len(out), 'go_capped': sum(1 for x in out if x['caps']), 'mechanisms': out}


def code_checks(d, T, offline, step, files):
    """check_code_refs.py and check_code_facts.py on the run (code plugin): outputs code-refs.json / code-facts.json, a summary line each,
    then code_guards. Never blocking: no network = references unchecked and facts UNCHECKABLE (network), said in the line."""
    reps = {}
    for name, tool, extra in (('code_refs', 'check_code_refs.py', []), ('code_facts', 'check_code_facts.py', ['--T', T] if T else [])):
        c, o = _run([tool, d] + extra + (['--offline'] if offline else []))
        try: rep = json.loads(o[o.index('{'):]) if c in (0, 1) else None
        except ValueError: rep = None
        if rep is None:
            step(name, 'skipped' if c == 2 else 'problems', (o.splitlines() or [''])[-1][:300]); continue
        out = d / (name.replace('_', '-') + '.json')
        out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8'); reps[name] = rep
        sm = rep.get('summary') or {}
        if name == 'code_refs':
            line = (f"{sm.get('references', 0)} references: {sm.get('verified', 0)} verified, {sm.get('failed', 0)} failed, {sm.get('unchecked', 0)} unchecked"
                    + (f", {sm['relocated']} relocated" if sm.get('relocated') else '') + (f", {sm['ambiguous']} ambiguous" if sm.get('ambiguous') else '') + "; "
                    f"snippets {sm.get('snippets_found', 0)}/{sm.get('snippets', 0)} found" + ('; offline: unchecked' if offline else ''))
            bad = sm.get('failed') or rep.get('errors')
        else:
            line = (f"{sm.get('facts', 0)} facts: {sm.get('confirmed', 0)} CONFIRMED, {sm.get('contradicted', 0)} CONTRADICTED, {sm.get('uncheckable', 0)} UNCHECKABLE"
                    + (f" {sm.get('uncheckable_reasons')}" if sm.get('uncheckable_reasons') else '') + (f"; {sm.get('unparsed')} unparsed" if sm.get('unparsed') else ''))
            bad = sm.get('contradicted')
        step(name, 'problems' if bad else 'ok', line, [str(out)])
    g = code_guards(d, reps.get('code_facts'), reps.get('code_refs'))
    if g is None: step('code_guards', 'skipped', 'no mechanisms.json'); return
    capped = [x for x in g['mechanisms'] if x['caps']]
    step('code_guards', 'problems' if capped or any('GO not allowed' in x for x in g['labels']) else 'ok',
         f"{g['go']} GO verdict(s), {g['go_capped']} capped" + (f"; labels: {'; '.join(g['labels'])}" if g['labels'] else '')
         + ''.join(f"\n  [{x['mechanism']}] {x['name']}: " + ' | '.join(x['caps']) for x in capped))
    (d / 'code-guards.json').write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding='utf-8'); files.append(str(d / 'code-guards.json'))


def verification(d):
    """Summary of DIR/state/verifier.json (written by verifier.py --state), or None when the verifier left no receipt."""
    try: v = json.loads((d / 'state' / 'verifier.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): return None
    return {k: v.get(k) for k in ('summary', 'fulltext_mode', 'fulltext_cap', 'fulltext_attempted', 'fulltext_obtained', 'fulltext_not_tried_cap', 'origins', 'gateway', 'model')}


def _config():
    try: return json.loads((P / 'config.json').read_text(encoding='utf-8'))
    except (OSError, ValueError): return {}


def contradictor_offer(d):
    """The one-line offer of a contradictor after delivery, or None (configured, same family as the host, CLI missing, already run, off)."""
    cfg = _config()
    o = (cfg.get('contradictor') or {}).get('offer') or {}
    fam = str(o.get('family') or '')
    if not o.get('enabled') or not fam or ck.contradictors() or (pathlib.Path(d) / 'contradictor.json').exists(): return None
    if (os.environ.get('VP_HOST') or cfg.get('host') or 'claude') == fam: return None   # the same family as the author: no second family
    try:
        raw = os.environ.get('VP_MODEL_COMMAND_' + fam.upper())
        exe = (json.loads(raw) if raw else ((cfg.get('model_command') or {}).get(fam) or {}).get('command') or [''])[0]
        if not raw and os.environ.get('VP_MODEL_BIN_' + fam.upper()): exe = os.environ['VP_MODEL_BIN_' + fam.upper()]
    except (ValueError, TypeError, IndexError): return None
    found = (os.path.isabs(exe) and os.access(exe, os.X_OK)) or bool(exe and shutil.which(exe))
    if not found: return None
    return rl.msg(rl.of_run(d), 'contra_offer', minutes=o.get('minutes') or '?')


def finish(d, T=None, plugins=(), offline=False, rw_csv=None, prisma=False, followups=False, prior_art=False, cost_usd=None, summary=False):
    d = pathlib.Path(d).resolve(); steps, files = [], []
    receipt = d / 'state' / 'finish_run.json'
    pre = []
    if prior_art:                                                 # the answer is written before the fingerprints: it is an input of check 13
        c0, o = _run(['prior_art.py', d]); pre.append({'step': 'prior_art', 'status': 'ok' if c0 == 0 else 'problems', 'detail': o})
        files.extend(_paths(o))
    if not prior_art: BL.enrich_file(d / 'REPORT.md')  # canonical URLs before checks, exports and receipt
    inputs = vc.fingerprints(d)                                   # before any step: a file changed later makes this receipt stale (check 13)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({'started_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), 'inputs': inputs, 'T': T,
                                   'plugins': list(plugins), 'offline': offline}, ensure_ascii=False, indent=1), encoding='utf-8')

    def step(name, status, detail, out=()):
        steps.append({'step': name, 'status': status, 'detail': detail}); files.extend(x for x in out if x not in files)
    steps.extend(pre)
    # 1 validate_card --header
    hdr = (d / 'state' / 'journal.jsonl').exists()
    c1, o = _run(['validate_card.py', d] + (['--header'] if hdr else []) + (['--prior-art'] if prior_art else []))
    step('validate_card' + (' --header' if hdr else ''), 'ok' if c1 == 0 else 'problems',
         ('' if hdr else 'header skipped: no state/journal.jsonl (injected mode); ') + o, [str(d / 'run.json')] if hdr and (d / 'run.json').exists() else [])
    # 2 validate_result
    if prior_art: c2 = 0; step('validate_result', 'skipped', 'prior-art mode: no result.json')
    elif (d / 'result.json').exists():
        c2, o = _run(['validate_result.py', d / 'result.json']); step('validate_result', 'ok' if c2 == 0 else 'problems', o)
    else: c2 = 1; step('validate_result', 'problems', 'result.json missing')
    # 3 retractions
    try:
        r = retractions(d, offline, rw_csv); sm = r['summary']; n = sum(sm.values())
        bad = {k: v['state'] for k, v in r['sources'].items() if v['state'] in ('retracted', 'concern', 'erratum')}
        unk = [k for k, v in r['sources'].items() if v['state'] == 'unknown']
        if not n: step('retractions', 'skipped', 'no DOI or PMID in card.json sources')
        else: step('retractions', 'problems' if bad or unk else 'ok', f'{n} sources: ' + ', '.join(f'{k} {v}' for k, v in sm.items() if v)
                   + (f'; flagged: {bad}' if bad else '') + (f'; unknown (stays unknown): {unk}' if unk else ''), [str(d / 'retractions.json')])
    except Exception as e: step('retractions', 'problems', f'{type(e).__name__}: {e}')
    # 4 law_checks
    if law_used(d, plugins):
        a = ['law_checks.py', d] + (['--T', T] if T else []) + [x for p in plugins for x in ('--plugin', p)] + (['--no-fetch'] if offline else [])
        c4, o = _run(a)
        try: s = json.loads(o.splitlines()[-1]); st = 'problems' if s.get('to_apply') else 'ok'
        except Exception: s, st = None, 'problems'
        step('law_checks', st if c4 == 0 else 'problems', o if s is None else f"to_apply {s.get('to_apply')}, to_flag {s.get('to_flag')} (applied by the orchestrator, SKILL.md section 7)",
             [s['out']] if s and s.get('out') else [])
    else: step('law_checks', 'skipped', 'no law plugin (--plugin or scope.md)')
    # 4b code plugin: code references and repository facts checked mechanically, GO verdicts capped by labels (never blocking)
    if code_used(d, plugins): code_checks(d, T, offline, step, files)
    # optional: PRISMA flow diagram, follow-up questions (before the exports, which append them to REPORT.html)
    for flag, name in ((prisma, 'prisma'), (followups, 'followups')):
        if flag:
            c, o = _run([f'{name}.py', d]); step(name, 'ok' if c == 0 else 'problems', o.splitlines()[-1] if o else '', _paths(o))
    # 5-6 exports
    if (d / 'REPORT.md').exists():
        xr = (['--prisma'] if prisma else []) + (['--followups'] if followups else [])
        for name, a in (('export_report', ['export_report.py', d, '--pdf', '--open'] + xr), ('export_data', ['export_data.py', d])):
            c, o = _run(a); pdf_note = [l for l in o.splitlines() if l.startswith('PDF:')]
            step(name, 'ok' if c == 0 else 'problems', (' '.join(pdf_note) or o.splitlines()[-1]) if o else '', _paths(o))
    else:
        for name in ('export_report', 'export_data'): step(name, 'skipped', 'no REPORT.md')
    # 7 follow-up run (followup.json, tools/followup.py): its report is delivered next to the parent's as FOLLOWUP-<n>.*, copies only
    if vc.is_followup(d):
        try:
            meta = json.loads((d / 'followup.json').read_text(encoding='utf-8')); parent = pathlib.Path(meta['parent']); n = int(meta['n'])
            if c1 == 0 and c2 == 0:
                done = []
                for ext in ('md', 'html', 'pdf'):
                    if (d / f'REPORT.{ext}').is_file():
                        shutil.copyfile(d / f'REPORT.{ext}', parent / f'FOLLOWUP-{n}.{ext}'); done.append(str(parent / f'FOLLOWUP-{n}.{ext}'))
                step('followup_deliver', 'ok', f'FOLLOWUP-{n} delivered next to the parent report (the parent files are unchanged)', done)
            else: step('followup_deliver', 'skipped', f'validation failed: FOLLOWUP-{n} not delivered')
        except (OSError, ValueError, KeyError) as e: step('followup_deliver', 'problems', f'{type(e).__name__}: {e}')
    out = {'dir': str(d), 'validation_passed': c1 == 0 and c2 == 0, 'steps': steps, 'files': files, 'verification': verification(d)}
    receipt.write_text(json.dumps({**json.loads(receipt.read_text(encoding='utf-8')), 'finished_utc': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                                   'validation_passed': out['validation_passed'], 'steps': [{k: s[k] for k in ('step', 'status')} for s in steps],
                                   'verification': out['verification']}, ensure_ascii=False, indent=1), encoding='utf-8')
    # 8 optional (--summary, off by default): SUMMARY.md / summary.json (tools/summary.py), after the receipt: its duration ends at finished_utc
    if summary and (d / 'REPORT.md').exists():
        c, o = _run(['summary.py', d] + (['--cost-usd', cost_usd] if cost_usd is not None else []))
        step('summary', 'ok' if c == 0 else 'problems', 'SUMMARY.md written' if c == 0 else o,
             [str(d / 'SUMMARY.md'), str(d / 'summary.json')] if c == 0 else [])
        out['summary'] = o if c == 0 else None
    offer = None if prior_art else contradictor_offer(d)
    out['contradictor_offer'] = offer
    if offer and out.get('summary'):                              # a line of SUMMARY.md, so the final message carries it (section 8)
        with open(d / 'SUMMARY.md', 'a', encoding='utf-8') as f: f.write(offer + '\n')
        out['summary'] = out['summary'].rstrip('\n') + '\n' + offer + '\n'
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='End steps of a run (SKILL.md section 8 + retraction check), one summary. No model.')
    ap.add_argument('run_dir'); ap.add_argument('--T'); ap.add_argument('--plugin', action='append', default=[])
    ap.add_argument('--offline', action='store_true', help='no network: retraction check from the cache, law_checks --no-fetch')
    ap.add_argument('--rw-csv', help='Retraction Watch CSV (crossref/retraction-watch-data), optional'); ap.add_argument('--json', action='store_true')
    ap.add_argument('--prisma', action='store_true', help='optional: PRISMA 2020 flow diagram (tools/prisma.py), also in REPORT.html')
    ap.add_argument('--followups', action='store_true', help='optional: follow-up questions (tools/followups.py), also in REPORT.html')
    ap.add_argument('--prior-art', action='store_true', help='optional "Prior art?" mode: PRIOR-ART.md (tools/prior_art.py), validate_card --prior-art')
    ap.add_argument('--summary', action='store_true', help='optional, off by default: SUMMARY.md / summary.json (tools/summary.py), a command-line tool not used by the skill by default')
    ap.add_argument('--cost-usd', type=float, help='with --summary: cost of the run reported by the host, shown in SUMMARY.md (else the receipts of the nested calls)')
    a = ap.parse_args(argv)
    if not pathlib.Path(a.run_dir).is_dir(): print(f'not a directory: {a.run_dir}', file=sys.stderr); return 2
    if a.T and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', a.T): ap.error(f'date expected as YYYY-MM-DD: {a.T!r}')
    r = finish(a.run_dir, a.T, a.plugin, a.offline, a.rw_csv, prisma=a.prisma, followups=a.followups, prior_art=a.prior_art, cost_usd=a.cost_usd, summary=a.summary)
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        for s in r['steps']:
            print(f"{s['step']:<24} {s['status']:<9} " + ' | '.join(x for x in str(s['detail']).splitlines()[:6] if x))
        v = r.get('verification')
        print('verification: ' + ('no state/verifier.json (tools/verifier.py verify ... --state <dir>/state not run)' if not v else
              f"{v.get('summary')}; full text {v.get('fulltext_obtained')}/{v.get('fulltext_attempted')} obtained/attempted"
              + (f", {v.get('fulltext_not_tried_cap')} beyond the cap" if v.get('fulltext_not_tried_cap') else '')
              + (f"; gateway pool {v['gateway'].get('pool')} cap {v['gateway'].get('cap')}" if v.get('gateway') else '')))
        print('validation: ' + ('passed' if r['validation_passed'] else 'FAILED (exit 1)'))
        for f in r['files']: print(f)
        if r.get('summary'): print('--- SUMMARY.md (--summary): copy these lines as is into your final message ---\n' + r['summary'].rstrip())
        elif r.get('contradictor_offer'): print(r['contradictor_offer'])
    return 0 if r['validation_passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
