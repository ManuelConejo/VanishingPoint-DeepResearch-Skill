#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Review exclusions before grouping and expansion. exclusion_triage.py EXCLUSIONS.tsv EXCLUSION-CHECK.tsv SUMMARY.json. Population: id. Opinions: id, sample (1/2/all), unjustified (yes/no). The initial population remains frozen even if exclusions are reinstated.'
import sys, argparse, math, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, Path
from common_v4 import read_tsv, write_json
class TriageRefusal(Refusal,ValueError):
    def __init__(self,message):Refusal.__init__(self,'exclusions_a_repair',message)
UNJUSTIFIED_EXCLUSION_THRESHOLD, SECOND_SAMPLE_SIZE = 0.2, 30
def compute(excluded,opinion,threshold=UNJUSTIFIED_EXCLUSION_THRESHOLD,second_size=SECOND_SAMPLE_SIZE):
    if not math.isfinite(threshold) or not 0<=threshold<=1 or type(second_size) is not int or second_size<1:raise ValueError('invalid threshold or second sample size')
    ids=set(excluded)
    if len(ids)!=len(excluded) or len({x['id'] for x in opinion})!=len(opinion):raise ValueError('duplicate exclusions or opinions')
    if any(x['id'] not in ids or x['unjustified'] not in ('yes','no') or x['sample'] not in ('1','2','all') for x in opinion):raise ValueError('opinion outside the population or invalid')
    first=[x for x in opinion if x['sample']=='1']
    second=[x for x in opinion if x['sample']=='2']
    ratio=lambda xs:sum(x['unjustified']=='yes' for x in xs)/len(xs) if xs else 0
    all=len(opinion)==len(ids)
    t1=ratio(first)
    t2=ratio(second)
    need, action, allowed = min(second_size, len(ids) - len(first)), 'no', True
    if not all and not first:
        allowed, action = False, 'first sample'
    elif not all and t1>threshold:
        if len(second)<need:
            allowed, action = False, 'second sample or entirety'
        elif t2>threshold:
            allowed, action = False, 'entirety'
    return dict(allowed=allowed,action=action,population=len(ids),checks=len(opinion),rest=len(ids)-len(opinion),
        ratio_first=t1,ratio_second=t2,UNJUSTIFIED_EXCLUSION_THRESHOLD=threshold,SECOND_SAMPLE_SIZE=second_size,
        reinstate=[x['id'] for x in opinion if x['unjustified']=='yes'])
def check_campaign(root):
    r=Path(root)
    population=r/'collection/EXCLUSIONS.tsv'
    opinion=r/'collection/EXCLUSION-CHECK.tsv'
    if not population.exists() and not opinion.exists():return
    import json
    config=r/'TRIAGE-PARAMETERS.json'
    params=json.loads(config.read_text()) if config.exists() else {}
    d=compute([x['id'] for x in read_tsv(population,['id'])],read_tsv(opinion,['id','sample','unjustified']),**params)
    if d['reinstate']:
        p=r/'collection/REINSTATEMENTS.tsv'
        reinstated={x['id'] for x in read_tsv(p,['id'])} if p.exists() else set()
        if set(d['reinstate'])-reinstated:raise TriageRefusal('unjustified exclusions not reinstated: '+', '.join(sorted(set(d['reinstate'])-reinstated)))
    if not d['allowed']:raise TriageRefusal('unjustified exclusions: repair before grouping or new reading; '+d['action']+' ; rest='+str(d['rest']))
if __name__=='__main__':
    p=Parser(description=__doc__)
    for k in ('exclusions','opinion','output'):p.add_argument(k,type=Path)
    p.add_argument('--threshold',type=float,default=UNJUSTIFIED_EXCLUSION_THRESHOLD)
    p.add_argument('--second-size',type=int,default=SECOND_SAMPLE_SIZE)
    a=p.parse_args()
    try:
        d=compute([x['id'] for x in read_tsv(a.exclusions,['id'])],read_tsv(a.opinion,['id','sample','unjustified']),a.threshold,a.second_size)
        write_json(a.output,d)
        print(d['action'])
        raise SystemExit(0 if d['allowed'] else 2)
    except (OSError,ValueError,KeyError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
