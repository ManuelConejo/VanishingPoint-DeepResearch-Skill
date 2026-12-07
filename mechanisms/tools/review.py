#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'review.py DEFECTS.tsv REVIEW-ARBITRATION.tsv EVIDENCE_DIR. Defects: remark_id, severity. Arbitration: remark_id, decision, item, excerpt. Each major defect requires corrected, withdrawn or kept with reason, local evidence and an exact passage. Others may remain in reserve. No blanket agreement.'
import sys, argparse, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path
from fact_classes import table, index
def check(defects,arbitrations,root):
    from package import check_tsv
    check_tsv(defects)
    check_tsv(arbitrations)
    ds=index(table(defects,['remark_id','gravity']),'remark_id')
    ars=index(table(arbitrations,['remark_id','decision','piece','excerpt']),'remark_id')
    if set(ds)!=set(ars):raise ValueError('remark sets differ, omission or unexpected item')
    for i,d in ds.items():
        a=ars[i]
        if a['decision'] not in ('corrected','withdrawn','kept with reason','reserve'):raise ValueError('unknown decision: '+i)
        if d['gravity'] in ('major (f.)','major','critique') or a['decision']!='reserve':
            if a['decision'] not in ('corrected','withdrawn','kept with reason'):raise ValueError('unresolved major defect: '+i)
            q=Path(a['piece'])
            r=safe_path(root)
            if not a['piece'] or q.is_absolute() or '..' in q.parts:raise ValueError('relative evidence required: '+i)
            t=safe_path(r/q).read_text(encoding='utf-8')
            if not a['excerpt'].strip() or a['excerpt'] not in t:raise ValueError('passage justification absent : '+i)
    return []
def confirm_scope(c,root):
    'Semantic judgment belongs to the reader; the tool binds the mission to both texts.'
    import hashlib
    fields=('corrected_sentence','backing_piece','backing_passage','backing_sha256','opinion_scope','reason','mission')
    if not all(c.get(k,'').strip() for k in fields):return False
    r=safe_path(root)
    q=Path(c['backing_piece'])
    if q.is_absolute() or '..' in q.parts:raise ValueError('relative backing required')
    p=safe_path(r/q)
    t=p.read_text(encoding='utf-8')
    if c['backing_passage'] not in t or hashlib.sha256(p.read_bytes()).hexdigest()!=c['backing_sha256']:raise ValueError('confirmation backing absent or stale')
    target=safe_path(r/c['piece']).read_text(encoding='utf-8')
    if c['corrected_sentence'] not in target:raise ValueError('corrected sentence absent')
    if c['opinion_scope'] not in ('does not exceed','exceeds','undecidable'):raise ValueError('unknown scope opinion')
    return c['opinion_scope']=='does not exceed'
def main():
    p=Parser(description=__doc__)
    for n in ('defects','arbitrations','pieces'):p.add_argument(n,type=Path)
    a=p.parse_args()
    try:
        check(a.defects,a.arbitrations,a.pieces)
        print('Arbitration justified row by row')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
