#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I curve.py TALLIES.tsv OUTPUT.tsv [--n N] [--seed N]. --history SEEN.tsv supplies previous tallies from the active campaign. --kind literature treats repo as a batch; thresholds are explicit. Input: repo, mechanism_id (empty for a repo without contribution). One row per repo in first-appearance order, duplicates have no effect. Output: repos_read, repo, new_items, cumulative, mean, window_contribution, stop. Average cumulative counts over N permutations; stop when the minimum repo count is reached and window contribution is strictly below threshold. Return 1 on typed refusal.'
import sys, argparse, random, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, write_tsv, read_tsv, options_table, positive, Path
from _interface41 import ERRORS, report
ORDER_COUNT, SEED, MIN_REPOS, WINDOW = 1000, 0, 8, 3
THRESHOLD, MAX_OPERATIONS = 2, 10000000
FIELDS = ('repos_read','repo','new_items','cumulative','mean','window_contribution','stop')
def main():
    p = Parser(description=__doc__)
    p.add_argument('tallies', type=Path)
    p.add_argument('output', type=Path)
    historical_rows = p.add_mutually_exclusive_group()
    historical_rows.add_argument('--history', type=Path, help='Previously seen items at the same grain; added before new tallies')
    p.add_argument('--n', type=positive, default=ORDER_COUNT)
    p.add_argument('--seed', type=int, default=SEED)
    p.add_argument('--kind', choices=('code', 'literature'), default='code')
    p.add_argument('--min-repos', type=positive, default=MIN_REPOS)
    p.add_argument('--window', type=positive, default=WINDOW)
    p.add_argument('--threshold', type=positive, default=THRESHOLD)
    p.add_argument('--max-operations', type=positive, default=MAX_OPERATIONS)
    options_table(p)
    a = p.parse_args()
    try:
        output = distinct_destination(a.output, [a.tallies] + ([a.history] if a.history else []))
        if a.history and output.exists():
            raise Refusal('collision', 'continuation output already exists')
        lines = read_tsv(a.tallies, ('repo','mechanism_id'), a.max_bytes, a.max_lines)
        if a.history:
            history = read_tsv(a.history, ('repo','mechanism_id'), a.max_bytes, a.max_lines)
            if {l['repo'].casefold() for l in history} & {l['repo'].casefold() for l in lines}:
                raise Refusal('repo_already_seen', 'a repo from the new tallies appears in the history')
            lines = history + lines
        repos = {}
        for l in lines:
            if not l['repo'].strip(): raise Refusal('invalid_repo', 'empty repo identifier')
            mechanisms = repos.setdefault(l['repo'], set())
            if l['mechanism_id'].strip(): mechanisms.add(l['mechanism_id'])
        if not repos: raise Refusal('empty_input', 'no repo in the tallies')
        if a.n * (len(repos) + sum(map(len, repos.values()))) > a.max_operations:
            raise Refusal('too_big', 'permutation calculation exceeds the budget')
        rng = random.Random(a.seed)
        order = list(repos)
        sums = [0]*len(order)
        for _ in range(a.n):
            rng.shuffle(order)
            seen = set()
            for i, d in enumerate(order):
                seen.update(repos[d])
                sums[i] += len(seen)
        results, seen, contributions = [], set(), []
        for i, (d, mechanisms) in enumerate(repos.items(), 1):
            new_items = len(mechanisms - seen)
            seen.update(mechanisms)
            contributions.append(new_items)
            contribution = sum(contributions[-a.window:])
            stop = i >= max(a.min_repos, a.window) and contribution < a.threshold
            results.append((i, d, new_items, len(seen), format(sums[i-1]/a.n, '.10g'), contribution, str(stop).lower()))
        write_tsv(output, FIELDS, results)
        domain = 'the code' if a.kind == 'code' else 'the literature'
        print(('Stopping rule reached: appears saturated for ' if stop else 'Stopping rule not reached for ') + domain)
        return 0
    except ERRORS + (KeyError, TypeError) as e:
        report(e)
        return 1
if __name__ == '__main__': sys.exit(main())
