#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'normalise_bibliography.py INDEX.tsv OUTPUT.tsv [--check]. Strict seven-column TSV without multiline cells; no network. Repair only attested forms: reading-level spelling, antecedent, tab after n/d and ambiguous multiple identities. Preserve the original; write new output and .anomalies.tsv (file:line). Removed aliases remain contribution candidates, never confirmed aliases. --check makes no repairs and returns 1 for anomalies. Otherwise return 1 for excluded rows, 0 if all usable (repairs logged), 2 for invalid file/schema. A return code 1 does not invalidate the entire pass: investigate reported rows. Install beside bibliography.py; load_rows also serves curve.py.'
import sys, argparse, pathlib, re, unicodedata
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from bibliography import COLS, ROLES, READINGS, identifiers
READING_FIELDS = {'summary': 'abstract', 'summary': 'abstract', 'abstract': 'abstract',
        'text': 'text', 'title': 'title', 'text': 'text', 'abstract': 'abstract', 'title': 'title'}
ANOMALIES = ['file', 'line', 'state', 'reason', 'raw']
def written_tsv(path, cols, rows):
    with open(path, 'x', encoding='utf-8', newline='') as f:
        f.write('\t'.join(cols) + '\n')
        for row in rows:
            vals = [str(x) for x in row]
            if any('\t' in x or '\n' in x or '\r' in x for x in vals):
                raise ValueError('multiline/tabbed cell forbidden')
            f.write('\t'.join(vals) + '\n')
def ambiguous(ids):
    return any(sum(i.startswith(k) for i in ids) > 1 for k in ('W', 'doi:', 'arxiv:'))
def load_lines(path, label, repair=False):
    obs, notes = [], []
    with open(path, encoding='utf-8-sig', newline='') as f:
        head = f.readline().rstrip('\r\n')
        if head.split('\t') != COLS:
            raise ValueError(f'{path}:1: strict header required: ' + '\t'.join(COLS))
        for no, raw in enumerate(f, 2):
            raw = raw.rstrip('\r\n')
            c, corrections = raw.split('\t'), []
            if repair:
                c = [unicodedata.normalize('NFC', x).strip() for x in c]
                if '\t'.join(c) != raw: corrections.append('Unicode NFC/surrounding whitespace')
                if len(c) == 6 and re.match('^n/?d\\s*\\S', c[1], re.I):
                    title = re.sub('^n/?d\\s*', '', c[1], flags=re.I)
                    c = [c[0], 'n/d', title] + c[2:]
                    corrections.append('tab restored after n/d')
            if repair and len(c) == 6:
                m = re.fullmatch('([12][0-9]{3})\\s+(.+)', c[1])
                if m:
                    c = [c[0], m[1], m[2]] + c[2:]
                    corrections.append('tab restored after year')
            if len(c) != 7:
                notes.append([str(path), no, 'excluded', f'{len(c)} columns at place of 7', raw.replace('\t', ' ⟶ ')])
                continue
            if repair:
                if re.fullmatch('arxiv-\\d{4}\\.\\d{4,5}(?:v\\d+)?',c[0],re.I):
                    c[0] = 'arXiv:' + c[0].split('-',1)[1]
                    corrections.append('normalised paper identifier')
                if c[3].casefold() == 'antecedent':
                    c[3] = 'antecedent'
                    corrections.append('role accent')
                reading_note = READING_FIELDS.get(c[5].casefold())
                if reading_note and reading_note != c[5]:
                    c[5] = reading_note
                    corrections.append('normalised reading level')
                ids, _ = identifiers(c[0])
                if ambiguous(ids):
                    previous = c[0]
                    first = re.split('\\s*[;|]\\s*', previous)[0]
                    pi, _ = identifiers(first)
                    if not pi or ambiguous(pi):
                        m = re.search('https?://[^\\s;|]+|\\bW\\d+\\b|(?:doi:)?10\\.\\d{4,9}/[^\\s;|]+|arxiv:[^\\s;|]+', previous, re.I)
                        first = m.group() if m else ''
                    c[0] = first
                    c[6] += ' ; identities removed, association to confirm: ' + previous
                    corrections.append('multiple aliases removed from the identity field')
            row = dict(zip(COLS, c))
            ids, ver = identifiers(c[0])
            patterns = []
            if not ids: patterns.append('public identifier absent from the first field')
            if ambiguous(ids): patterns.append('several non-equivalent identifiers of the same type')
            if c[3] not in ROLES: patterns.append('invalid role: ' + c[3])
            if c[5] not in READINGS: patterns.append('invalid reading: ' + c[5])
            if any(not v for v in c): patterns.append('cell empty : use n/d if value unknown')
            if patterns:
                notes.append([str(path), no, 'excluded', '; '.join(patterns), raw.replace('\t', ' ⟶ ')])
                continue
            if corrections: notes.append([str(path), no, 'repaired', '; '.join(corrections), raw.replace('\t', ' ⟶ ')])
            all, _ = identifiers(' '.join(c))
            obs.append(dict(row, observation_id=f'{label}:{no}', provenance=label, file=str(path), line=str(no), ids=ids, versions=';'.join(ver),
                            candidates_outside_field=' ; '.join(sorted(all - ids)), alerts=''))
    return obs, notes
def main():
    p = Parser(description=__doc__)
    p.add_argument('input')
    p.add_argument('output')
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    outputs = [a.output, a.output + '.anomalies.tsv']
    if pathlib.Path(a.input).resolve() in [pathlib.Path(x).resolve() for x in outputs]: p.error('outputs distinct of the original required')
    if any(pathlib.Path(x).exists() for x in outputs): p.error('output existing')
    try:
        obs, notes = load_lines(a.input, 'validation', not a.check)
        written_tsv(a.output, COLS, ([o[k] for k in COLS] for o in obs))
        written_tsv(outputs[1], ANOMALIES, notes)
    except (OSError, UnicodeError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    for f, n, state, reason, _ in notes: print(f'{f}:{n}: {state} : {reason}', file=sys.stderr)
    print(f'{len(obs)} lines usable ; log : {outputs[1]}')
    return int(any(n[2] == 'excluded' for n in notes))
if __name__ == '__main__': raise SystemExit(main())
