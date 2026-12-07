# SPDX-License-Identifier: Apache-2.0
'Final guards that declaration markers never bypass.'
import sys, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import read_queue, read_json
from fact_classes import compute, table
def final_check(root,file=None):
    r, errors, measures = Path(root), [], []
    evidence=(r/'tally/SUPPORT.json').exists() or (r/'EXCERPT-CHECK.json').exists() or (r/'MEASURES.tsv').exists()
    file=file or (r/'QUEUE.tsv' if (r/'QUEUE.tsv').exists() else None)
    if evidence or file or any((r/'sheets').glob('*.md')):
        try:
            if not file:raise ValueError('Computed QUEUE.tsv required for a mechanisms delivery')
            params=read_json(r/'CLASSES-PARAMETERS.json')
            computed=compute(r,params['MIN_SYSTEMS'])
            from support import coverage
            current=coverage(table(r/'tally/GRID.tsv',['mech_id','excerpt_id','status']),table(r/'tally/SAMPLE.tsv',['mech_id','excerpt_id','status']))
            if not (r/'SUPPORT-COVERAGE.json').exists() or read_json(r/'SUPPORT-COVERAGE.json')!=current:raise ValueError('support coverage absent or stale: recompute and attach SUPPORT-COVERAGE.json')
            delivered=read_queue(file)
            if delivered!=computed:raise ValueError('classes or facts differ from calculation on current evidence')
            bad={x['mechanism'] for x in computed if x['class']=='support contested'}
            measures=[x for x in table(r/'MEASURES.tsv',['mech_id']) if x['mech_id'] not in bad]
        except (OSError,ValueError,TypeError,KeyError) as e:errors.append('truth check: '+str(e))
    try:
        from track_mix import check_coverage as check_track_mix
        check_track_mix(r.parent if (r.parent/'MISSIONS.tsv').exists() else r)
        from measures import check_coverage
        passages=[]
        for q in r.glob('*PAPERS*.json'):passages.extend(read_json(q).get('confirmed_passages',[]))
        if (r/'EXCERPT-CHECK.json').exists() and (r/'EXCERPTS.tsv').exists():
            check_report=read_json(r/'EXCERPT-CHECK.json')
            ids={x['excerpt_id'] for x in check_report.get('excerpts',[]) if x.get('source_kind')=='page' and x.get('present')}
            from check_excerpts import read_excerpts
            passages.extend(dict(excerpt_id=x['excerpt_id'],passage=x['text']) for x in read_excerpts(r/'EXCERPTS.tsv',100000000,1000000) if x['excerpt_id'] in ids)
        check_coverage(passages,table(r/'MEASURES.tsv',['excerpt_id','value']) if (r/'MEASURES.tsv').exists() else [])
    except (OSError,ValueError,KeyError) as e:errors.append('linkage papers and track_mix : '+str(e))
    from candidate_sentences import unmeasured_effects,measures_of_file
    for p in [r/'INDEX.md',*(r/'sheets').glob('*.md')]:
        if not p.exists():continue
        t=p.read_text(encoding='utf-8')
        errors.extend(str(p.name)+' : '+e for e in unmeasured_effects(t,measures_of_file(p,t,measures)))
    d=r/'guide/review'
    if not d.exists():d=r/'review'
    if any((d/n).exists() for n in ('DEFECTS.tsv','REVIEW-ARBITRATION.tsv')):
        try:
            from review import check
            check(d/'DEFECTS.tsv',d/'REVIEW-ARBITRATION.tsv',r)
        except (OSError,ValueError,TypeError,KeyError) as e:errors.append('arbitration of review : '+str(e))
    return errors
if __name__=='__main__':
    import argparse
    p=Parser(description=__doc__)
    p.add_argument('dir',type=Path)
    p.add_argument('--queue',type=Path)
    a=p.parse_args()
    errors=final_check(a.dir,a.queue)
    for e in errors:print(e,file=sys.stderr)
    print('Truth check: '+('refusal' if errors else 'compliant'))
    raise SystemExit(int(bool(errors)))
