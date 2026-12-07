#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I group_agreement.py ASSIGNMENT_A.tsv ASSIGNMENT_B.tsv OUTPUT.json. Columns: tally_id, group_id. Require the same non-empty tally set and one assignment per tally. Adjusted Rand is invariant to group names. In each direction, retain the target group with maximum overlap if it meets BOTH recall and precision. Inclusive thresholds; break overlap ties by group name.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, write_json, index_unique, read_tsv, options_table, Path
from _interface41 import ERRORS, report
RECALL_THRESHOLD, PRECISION_THRESHOLD = 0.8, 0.8
def pair_count(n):
    return n*(n-1)//2
def own(intersections, sources, targets, recall, precision):
    result, best = [], {}
    for (s, c), n in intersections.items():
        previous = best.get(s)
        if previous is None or (-n, c) < (-previous[1], previous[0]):
            best[s] = (c, n)
    for s in sorted(sources):
        c, n = best[s]
        r = n/sources[s]
        p = n/targets[c]
        if r >= recall and p >= precision:
            result.append({'source_group':s, 'target_group':c, 'common':n, 'recall':r, 'precision':p})
    return result
def main():
    p = Parser(description=__doc__)
    p.add_argument('assignment_a', type=Path)
    p.add_argument('assignment_b', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--recall-threshold', type=float, default=RECALL_THRESHOLD)
    p.add_argument('--precision-threshold', type=float, default=PRECISION_THRESHOLD)
    options_table(p)
    a = p.parse_args()
    try:
        from exclusion_triage import check_campaign
        check_campaign(a.assignment_a.parent.parent if a.assignment_a.parent.name=='mechanisms' else a.assignment_a.parent)
        output = distinct_destination(a.output, [a.assignment_a, a.assignment_b])
        if not (0 <= a.recall_threshold <= 1 and 0 <= a.precision_threshold <= 1):
            raise Refusal('invalid_option', 'finite thresholds between zero and one required')
        partitions = []
        for path in (a.assignment_a, a.assignment_b):
            lines = read_tsv(path, ('tally_id','group_id'), a.max_bytes, a.max_lines)
            partition = index_unique(lines, 'tally_id')
            if not partition or any(not l['group_id'].strip() for l in lines):
                raise Refusal('invalid_assignment', 'non-empty assignment and groups required')
            partitions.append({k:l['group_id'] for k,l in partition.items()})
        x,y = partitions
        if x.keys() != y.keys():
            raise Refusal('different_sets', 'both assignments must cover the same tallies')
        ca = Counter(x.values())
        cb = Counter(y.values())
        intersections = Counter((x[k], y[k]) for k in x)
        pairs = pair_count(len(x))
        pair_sum = sum(pair_count(n) for n in intersections.values())
        sa = sum(pair_count(n) for n in ca.values())
        sb = sum(pair_count(n) for n in cb.values())
        numerator = 2*(pair_sum*pairs - sa*sb)
        denominator = (sa+sb)*pairs - 2*sa*sb
        index = numerator/denominator if denominator else 1.0
        result = {'adjusted_rand':index, 'tallies':len(x), 'groups_a':len(ca), 'groups_b':len(cb),
                    'recall_threshold':a.recall_threshold, 'precision_threshold':a.precision_threshold,
                    'a_to_b':own(intersections, ca, cb, a.recall_threshold, a.precision_threshold),
                    'b_to_a':own(Counter({(b,a):n for (a,b),n in intersections.items()}), cb, ca, a.recall_threshold, a.precision_threshold)}
        write_json(output, result)
        print('Adjusted Rand:', format(index, '.6g'))
        return 0
    except ERRORS as e:
        report(e)
        return 1
if __name__ == '__main__': sys.exit(main())
