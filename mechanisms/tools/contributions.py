#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I contributions.py CONTRIBUTIONS.tsv BASE.tsv OUTPUT.tsv. Contributions: contribution_id, wave (current batch), class, base_id, reason; BASE: base_id. Variant/duplicate require an existing base; discarded requires a reason. Output: wave, new, variant, duplicate, discarded counts. Return 1 on refusal. Counts help assess apparent saturation; no automatic threshold.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, distinct_destination, write_tsv, index_unique, read_tsv, options_table, Path
CLASSES, CLASSES_WITH_BASE = ('new', 'variant', 'duplicate', 'discarded'), ('variant', 'duplicate')
def main():
    p = Parser(description=__doc__)
    for name in ('contributions','base','output'):
        p.add_argument(name, type=Path)
    options_table(p)
    a = p.parse_args()
    try:
        output = distinct_destination(a.output, [a.contributions, a.base])
        base = index_unique(read_tsv(a.base, ['base_id'], a.max_bytes, a.max_lines), 'base_id')
        contributions = read_tsv(a.contributions, ['contribution_id','wave','class','base_id','reason'], a.max_bytes, a.max_lines)
        index=index_unique(contributions, 'contribution_id')
        def target(ident,visited):
            if ident in base:return
            if ident in visited:raise Refusal('contributions_cycle','cycle of references between contributions')
            line=index.get(ident)
            if not line or line['class']=='discarded':raise Refusal('unknown_base','base_id absent or contribution discarded: '+ident)
            if line['class']=='new':return
            target(line['base_id'],visited|{ident})
        counts = {}
        for line in contributions:
            wave, class_, b, reason = (line[k] for k in ('wave','class','base_id','reason'))
            if not wave.strip():
                raise Refusal('invalid_wave', 'wave empty')
            if class_ not in CLASSES:
                raise Refusal('unknown_class', 'class of contribution unknown')
            if class_ in CLASSES_WITH_BASE and not b:raise Refusal('unknown_base','base_id required')
            if b:target(b,{line['contribution_id']})
            if class_ == 'discarded' and not reason.strip():
                raise Refusal('missing_reason', 'reason required for a discarded contribution')
            counts.setdefault(wave, Counter())[class_] += 1
        write_tsv(output, ['wave', *CLASSES], ([v, *[c[k] for k in CLASSES]] for v, c in counts.items()))
        print(len(contributions), 'contributions checked;', len(counts), 'waves')
        return 0
    except (Refusal, OSError, ValueError, UnicodeError) as e:
        print('REFUSED [' + (e.code if isinstance(e, Refusal) else 'invalid_input') + '] : ' +
              (str(e) if isinstance(e, Refusal) else 'invalid input or output: '+str(e)), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
