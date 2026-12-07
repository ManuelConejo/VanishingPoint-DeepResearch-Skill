#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Two discard opinions, one round. Judges do not rank. judgment.py prepare CANDIDATES.tsv DIR --seed N. judgment.py merge DIR JUDGE1.tsv JUDGE2.tsv [JUDGE3.tsv] --out DECISIONS.tsv. Disagreement requires evidence-based arbitration, otherwise rc=2 and to-arbitrate.tsv. The planted decoy must be discarded; otherwise discarding is uncalibrated (rc=2).'
import sys, argparse, random, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path, write_json, write_tsv, read_json, read_tsv, check_no_rank
JUDGE_FIELDS, CANDIDATE_FIELDS = ['id', 'verdict', 'reason', 'sourced_reason'], ['id', 'neutral_description', 'pieces']
DECISION_FIELDS=['mechanism','decision','reason','judges_opinions']
REASONS=('off topic','duplicate','not reusable')
def prepare(a):
    candidates=read_tsv(a.candidates,CANDIDATE_FIELDS+['seen_in','what_to_measure'])
    if len({r['id'] for r in candidates})!=len(candidates) or any(not r[c].strip() for r in candidates for c in CANDIDATE_FIELDS+['seen_in','what_to_measure']):raise ValueError('incomplete (including seen_in), empty or duplicate candidate')
    if any(re.fullmatch('J\\d+',r['id']) for r in candidates):raise ValueError('J prefix reserved for labels')
    random.Random(a.seed).shuffle(candidates)
    d=safe_path(a.dir)
    if any((d/n).exists() for n in ('key.json','to-judge.tsv')):raise ValueError('existing preparation')
    key={'J'+str(i).zfill(2):r for i,r in enumerate(candidates,1)}
    write_json(d/'key.json',key)
    write_tsv(d/'to-judge.tsv',CANDIDATE_FIELDS,[dict(id=k,neutral_description=v['neutral_description'],pieces=v['pieces']) for k,v in key.items()])
    print(len(key),'candidates prepared; private key preserved')
    return 0
def read_judge(p,key,expected,partial=False):
    opinion={}
    for r in read_tsv(p,JUDGE_FIELDS):
        i=key[r['id']]['id'] if r['id'] in key else r['id']
        if i not in expected or i in opinion or any(not r[k].strip() for k in JUDGE_FIELDS):raise ValueError('incomplete, unknown or duplicate opinion')
        if r['verdict'] not in ('keep','discard'):raise ValueError('verdict limited to keep or discard')
        if (r['verdict']=='discard' and r['reason'] not in REASONS) or (r['verdict']=='keep' and r['reason']!='none'):raise ValueError('invalid discard reason')
        opinion[i]=r
    if not partial and set(opinion)!=expected:raise ValueError('candidate sets differ')
    return opinion
def combine(a):
    d=safe_path(a.dir)
    if (d/'key.json').exists():
        key=read_json(d/'key.json')
        candidates={r['id']:r for r in key.values()}
        if len(candidates)!=len(key):raise ValueError('duplicate key')
    elif a.candidates:
        key={}
        rows=read_tsv(a.candidates,CANDIDATE_FIELDS+['seen_in','what_to_measure'])
        candidates={r['id']:r for r in rows}
        if len(candidates)!=len(rows):raise ValueError('duplicate candidates')
    else:raise ValueError('key or --candidates required, including seen_in')
    if any(not c.get(k,'').strip() for c in candidates.values() for k in CANDIDATE_FIELDS+['seen_in','what_to_measure']):raise ValueError('candidate incomplete, including seen_in')
    expected=set(candidates)
    j1=read_judge(a.judge1,key,expected,True)
    j2=read_judge(a.judge2,key,expected,True)
    arbitrations={i for i in expected if i not in j1 or i not in j2 or (j1.get(i,dict(verdict='reserved'))['verdict'],j1[i]['reason'])!=(j2.get(i,dict(verdict='reserved'))['verdict'],j2[i]['reason'])}
    j3=read_judge(a.judge3,key,expected,True) if a.judge3 else {}
    missing=arbitrations-set(j3)
    if missing:
        labels={v['id']:k for k,v in key.items()}
        rows=[dict(id=labels.get(i,i),verdict_judge1=j1.get(i,dict(verdict='reserved'))['verdict'],verdict_judge2=j2.get(i,dict(verdict='reserved'))['verdict'],pieces=candidates[i]['pieces'],reason_judge1=j1.get(i,dict(sourced_reason='opinion missing'))['sourced_reason'],reason_judge2=j2.get(i,dict(sourced_reason='opinion missing'))['sourced_reason']) for i in sorted(missing)]
        p=d/'to-arbitrate.tsv'
        if p.exists():
            if read_tsv(p,list(rows[0]))!=rows:raise ValueError('existing arbitration differs')
        else:write_tsv(p,list(rows[0]),rows)
        print('ARBITRATION REQUIRED :',len(rows))
        return 2
    rows=[]
    for i in sorted(expected):
        opinion=[j1.get(i,dict(verdict='reserved',sourced_reason='opinion missing')),j2.get(i,dict(verdict='reserved',sourced_reason='opinion missing'))]+([j3[i]] if i in arbitrations else [])
        choices=j3[i] if i in arbitrations else j1[i]
        text=('evidence-based arbitration' if i in arbitrations else 'agreement')+' ; '+' ; '.join('judge'+str(n)+'='+x['verdict']+' : '+x['sourced_reason'] for n,x in enumerate(opinion,1))
        text=re.sub('\\bJ\\d+\\b',lambda m:key[m[0]]['id'] if m[0] in key else m[0],text)
        check_no_rank(text)
        rows.append(dict(mechanism=i,decision=choices['verdict'],reason=choices['reason'],judges_opinions=text))
    if a.decoy and (a.decoy not in expected or next(r for r in rows if r['mechanism']==a.decoy)['decision']!='discard'):
        print('Discarding uncalibrated: decoy absent or kept; repeat opinions',file=sys.stderr)
        return 2
    write_tsv(a.output,DECISION_FIELDS,rows)
    print(len(rows),'discard decisions; no priority order')
    return 0
def main():
    p=Parser(description=__doc__)
    cmd=p.add_subparsers(dest='cmd',required=True)
    q=cmd.add_parser('prepare')
    q.add_argument('candidates',type=Path)
    q.add_argument('dir',type=Path)
    q.add_argument('--seed',type=int,required=True)
    q.add_argument('--require-backing',action='store_true',help='compatibility: backing is always required')
    q=cmd.add_parser('combine')
    q.add_argument('dir',type=Path)
    q.add_argument('judge1',type=Path)
    q.add_argument('judge2',type=Path)
    q.add_argument('judge3',nargs='?',type=Path)
    q.add_argument('--out', dest='output',type=Path,required=True)
    q.add_argument('--candidates',type=Path)
    q.add_argument('--decoy',default='T001')
    a=p.parse_args()
    try:return prepare(a) if a.cmd=='prepare' else combine(a)
    except (OSError,ValueError,TypeError,KeyError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
