#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'compare.py QUEUE.tsv SYSTEM.md COMPARISON.tsv. Each mechanism: mech_id, status (already done/not applicable/absent), citation, observed_defect (optional, exact citation of a defect in SYSTEM.md). Check coverage, citations and statuses; relevance requires reading.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import read_queue, read_tsv, safe_path
def check(file,description,comparison):
    expected={r['mechanism'] for r in read_queue(file)}
    text=safe_path(description).read_text(encoding='utf-8')
    if not text.strip():raise ValueError('empty system description')
    lines=read_tsv(comparison,['mech_id','status','citation','observed_defect'])
    if len(lines)!=len(expected) or {r['mech_id'] for r in lines}!=expected:raise ValueError('each mechanism must appear exactly once')
    for r in lines:
        if r['status'] not in ('already done','not applicable','absent'):raise ValueError('status unknown')
        if not r['citation'].strip() or r['citation'] not in text:raise ValueError('cited justification absent from the description')
        if r['observed_defect'] and r['observed_defect'] not in text:raise ValueError('observed defect not cited in the description')
    return lines
def main():
    p=Parser(description=__doc__)
    for name in ('queue','description','comparison'):p.add_argument(name,type=Path)
    a=p.parse_args()
    try:
        print(len(check(a.queue,a.description,a.comparison)),'mechanisms compared against description')
        return 0
    except (OSError,ValueError,TypeError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
