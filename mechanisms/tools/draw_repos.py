#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I draw_repos.py CANDIDATES.tsv OUTPUT.tsv --n N --seed G. Input/output columns: repo, track, form; supply pre-triaged A candidates. Draw without scores or ranks: alternate tracks in rounds, prefer least-used forms within each track then globally, break ties with the seed. Skip exhausted tracks. Select each repo once even if it appears in several tracks. Normalise case; input order has no effect. Write the seed to stdout. Refuse N exceeding available distinct repos without publishing a partial draw or overwriting input.'
import sys, argparse, random, pathlib
sys.dont_write_bytecode=True
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, write_tsv, read_tsv, options_table, positive, Path
from _interface41 import ERRORS, show_refusal, repo_name
FIELDS = ('repo', 'track', 'form')
def draw(lines, n, seed):
    candidates = set()
    for l in lines:
        repo = repo_name(l['repo']).lower()
        track, form = l['track'].strip(), l['form'].strip()
        if not track or not form or any(c in track + form for c in '\t\r\n\x00'):
            raise Refusal('invalid_candidate', 'non-empty, simple track and form required')
        candidates.add((repo, track, form))
    if n > len({d for d, _, _ in candidates}):
        raise Refusal('insufficient_candidates', 'requested count exceeds available distinct repos')
    rng, groups = random.Random(seed), {}
    for d, v, f in sorted(candidates):
        groups.setdefault(v, {}).setdefault(f, []).append(d)
    tracks = sorted(groups)
    rng.shuffle(tracks)
    for forms in groups.values():
        for repos in forms.values():
            rng.shuffle(repos)
    counts_forms = Counter()
    counts_local, seen, result = Counter(), set(), []
    while len(result) < n:
        for track in tracks:
            forms = groups[track]
            for repos in forms.values():
                while repos and repos[-1] in seen:
                    repos.pop()
            available = [f for f in sorted(forms) if forms[f]]
            if not available:
                continue
            minimum = min((counts_local[track, f], counts_forms[f]) for f in available)
            choices = [f for f in available if (counts_local[track, f], counts_forms[f]) == minimum]
            form = rng.choice(choices)
            repo = forms[form].pop()
            seen.add(repo)
            counts_forms[form] += 1
            counts_local[track, form] += 1
            result.append((repo, track, form))
            if len(result) == n:
                break
    return result
def main():
    p = Parser(description=__doc__)
    p.add_argument('candidates', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--n', type=positive, required=True)
    p.add_argument('--seed', type=int, required=True)
    options_table(p)
    a = p.parse_args()
    try:
        output = distinct_destination(a.output, [a.candidates])
        lines = read_tsv(a.candidates, FIELDS, a.max_bytes, a.max_lines)
        result = draw(lines, a.n, a.seed)
        write_tsv(output, FIELDS, result)
        print(len(result), 'repos drawn; seed =', a.seed)
        return 0
    except ERRORS as e:
        return show_refusal(e)
if __name__ == '__main__':
    sys.exit(main())
