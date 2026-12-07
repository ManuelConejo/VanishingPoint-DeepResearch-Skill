#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Reproducible choice of the next search mission, without network. track_mix.py REGISTER.tsv [--priority mechanisms|results] [--budget N]. One row per contribution; an empty contribution retains missions without gain. Columns: mission, order, track (code/papers), mechanism_id, confirmed_new (yes/no), value, unit, source_read (read source identifier), confirmed_passage (yes/no). Record checked contributions only. Results require mechanism, finite number, unit, source and confirmed passage. Checks and writing are not search missions. UNMEASURED experiment: remove this track mix if it changes nothing. Cycle: track_mix.py ACTION CAMPAIGN MISSION; track_mix.py prepare CAMPAIGN MISSION --track code|papers [--reason TEXT]; track_mix.py finish CAMPAIGN MISSION [TRACK-MIX-CONTRIBUTIONS.json]; track_mix.py check CAMPAIGN. prepare requires mission and track, finish requires mission; without contributions, search ends without gain.'
import sys, argparse, csv, json, math, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
WINDOW, CODE_TRIAL, PAPERS_TRIAL, CODE_FLOOR = 3, 2, 2, 2
PAPERS_FLOOR, CODE_SHARE, PRIORITY, TRACKS = 2, 0.7, 'mechanisms', ('code', 'papers')
FIELDS = ('mission', 'order', 'track', 'mechanism_id', 'confirmed_new', 'value', 'unit', 'source_read', 'confirmed_passage')
def decide(a):
    if not math.isfinite(a.code_share) or not 0 < a.code_share < 1:
        raise ValueError('code-share strictly between 0 and 1 required')
    minimum = dict(code=max(a.code_trial,a.code_floor), papers=max(a.papers_trial,a.papers_floor))
    if min(a.window,a.code_trial,a.papers_trial,a.code_floor,a.papers_floor)<1:
        raise ValueError('strictly positive window, trials and floors required')
    if a.budget is not None and a.budget < sum(minimum.values()):
        raise ValueError('search budget below trials and floors; reduce scope before starting')
    missions, orders = {}, {}
    with a.register.open(encoding='utf-8',newline='') as f:
        r=csv.DictReader(f,delimiter='\t',quoting=csv.QUOTE_NONE)
        if r.fieldnames != list(FIELDS):raise ValueError('columns required : '+', '.join(FIELDS))
        for l in r:
            if None in l or any(v is None for v in l.values()):raise ValueError('malformed line')
            m=l['mission']
            o=int(l['order'])
            v=l['track']
            if not m or o<1 or v not in TRACKS:raise ValueError('invalid mission, order or track')
            if l['confirmed_new'] not in ('yes','no') or l['confirmed_passage'] not in ('yes','no'):
                raise ValueError('yes/no confirmations required')
            if m in missions and (missions[m]['order'],missions[m]['track'])!=(o,v):raise ValueError('inconsistent mission')
            if o in orders and orders[o]!=m:raise ValueError('order assigned to two missions')
            orders[o]=m
            t=missions.setdefault(m,dict(order=o,track=v,new_items=set(),results=set()))
            if l['confirmed_new']=='yes':
                if not l['mechanism_id']:raise ValueError('new without an identifier')
                t['new_items'].add(l['mechanism_id'])
            if l['value'] and l['confirmed_passage']=='yes':
                x=float(l['value'].replace(',','.'))
                if not math.isfinite(x) or not all(l[c].strip() for c in ('unit','source_read')):
                    raise ValueError('confirmed result incomplete or non-numeric')
                t['results'].add((l['mechanism_id'],x,l['unit'],l['source_read']))
    by_track, seen, measures = {v: [] for v in TRACKS}, set(), set()
    for t in sorted(missions.values(),key=lambda t:t['order']):
        ns=t['new_items']-seen
        rs=t['results']-measures
        seen.update(t['new_items'])
        measures.update(t['results'])
        by_track[t['track']].append((len(ns),len(rs)))
    n={v:len(by_track[v]) for v in TRACKS}
    floors={v:dict(done=n[v],minimum=getattr(a,v+'_floor'),reached=n[v]>=getattr(a,v+'_floor')) for v in TRACKS}
    yields={}
    for v in TRACKS:
        recent=by_track[v][-a.window:]
        yields[v]=dict(missions=len(recent),mechanisms=sum(x[0] for x in recent)/len(recent) if recent else 0,
                           results=sum(x[1] for x in recent)/len(recent) if recent else 0)
    stops=dict(code=a.code_stopped,papers=a.papers_stopped)
    if any(stops[v] and n[v]<minimum[v] for v in TRACKS):
        raise ValueError('curve declared stopped before a trial or floor: revise the protocol')
    part=dict(code=a.code_share,papers=1-a.code_share)
    def departure(choices):
        return max(choices,key=lambda v:part[v]*(sum(n.values())+1)-n[v])
    choices=[v for v in TRACKS if n[v]<minimum[v]]
    if a.budget is not None and len(missions)>=a.budget:
        track, reason = None, 'budget exhausted; no saturation inferred'
    elif choices:
        track, reason = departure(choices), 'trial both tracks and meet floors before yield'
    else:
        choices=[v for v in TRACKS if not stops[v]]
        other='results' if a.priority=='mechanisms' else 'mechanisms'
        scores={v:(yields[v][a.priority],yields[v][other]) for v in choices}
        if not choices:
            track, reason = None, 'both curves have stopped their track'
        else:
            best=max(scores.values())
            equal=[v for v in choices if scores[v]==best]
            track=departure(equal)
            reason=('tie: initial share then code/papers order' if len(equal)>1 else
                    'recent yield per mission; priority '+a.priority+', then '+other+' ; tracks open by their curve')
    return dict(track=track,reason=reason,floors=floors,yields=yields,
                window=a.window,priority=a.priority,initial_share=part,trials=dict(code=a.code_trial,papers=a.papers_trial))
def main():
    p=Parser(description=__doc__)
    p.add_argument('register',type=Path)
    for name,val in (('window',WINDOW),('code-trial',CODE_TRIAL),('papers-trial',PAPERS_TRIAL),
                    ('code-floor',CODE_FLOOR),('papers-floor',PAPERS_FLOOR)):
        p.add_argument('--'+name,type=int,default=val)
    p.add_argument('--code-share',type=float,default=CODE_SHARE)
    p.add_argument('--priority',choices=('mechanisms','results'),default=PRIORITY)
    p.add_argument('--budget',type=int)
    p.add_argument('--code-stopped',action='store_true')
    p.add_argument('--papers-stopped',action='store_true')
    try:
        print(json.dumps(decide(p.parse_args()),ensure_ascii=False,sort_keys=True))
        return 0
    except (OSError,ValueError,KeyError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
def _parameters(r):
    from types import SimpleNamespace
    p=Path(r)/'TRACK-MIX-PARAMETERS.json'
    values=dict(window=WINDOW,code_trial=CODE_TRIAL,papers_trial=PAPERS_TRIAL,code_floor=CODE_FLOOR,
        papers_floor=PAPERS_FLOOR,code_share=CODE_SHARE,priority=PRIORITY,budget=None,code_stopped=False,papers_stopped=False)
    if p.exists():values.update(json.loads(p.read_text()))
    values['register']=Path(r)/'log/TRACK-MIX.tsv'
    return SimpleNamespace(**values)
def _load_searches(r):
    p=Path(r)/'log/SEARCHES.json'
    return json.loads(p.read_text()) if p.exists() else {}
def _write_searches(r,d):
    p=Path(r)/'log/SEARCHES.json'
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
def lock_cycle(function):
    import functools
    @functools.wraps(function)
    def call(r,*args,**kwargs):
        import fcntl
        d=Path(r)/'log'
        d.mkdir(parents=True,exist_ok=True)
        with (d/'.track_mix.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return function(r,*args,**kwargs)
    return call
@lock_cycle
def prepare_search(r,mission,track,reason):
    import subprocess
    def now():return subprocess.check_output([sys.executable,'-I',str(Path(__file__).with_name('clock.py'))],text=True).strip()
    if track not in TRACKS or not mission.strip():raise ValueError('mission and track required')
    from exclusion_triage import check_campaign
    check_campaign(r)
    d=_load_searches(r)
    if mission in d:raise ValueError('search mission already submitted')
    p=_parameters(r).register
    p.parent.mkdir(parents=True,exist_ok=True)
    if not p.exists():p.write_text('\t'.join(FIELDS)+'\n')
    choices=decide(_parameters(r))
    if choices['track']!=track and not reason.strip():raise ValueError('track differs from the mix: written reason required')
    d[mission]=dict(track=track,choices=choices['track'],reason=reason,date_utc=now(),finished=False)
    _write_searches(r,d)
    return choices
@lock_cycle
def finish_search(r,mission,contributions):
    import subprocess
    def now():return subprocess.check_output([sys.executable,'-I',str(Path(__file__).with_name('clock.py'))],text=True).strip()
    d=_load_searches(r)
    if mission not in d:raise ValueError('search mission not declared')
    a, rows = _parameters(r), []
    with a.register.open(newline='') as f:rows=list(csv.DictReader(f,delimiter='\t'))
    previous=[x for x in rows if x['mission']==mission]
    order, new_items = previous[0]['order'] if previous else str(max([int(x['order']) for x in rows] or [0]) + 1), []
    for x in contributions or [{}]:
        y={k:x.get(k,'') for k in FIELDS}
        y.update(mission=mission,order=order,track=d[mission]['track'])
        y['confirmed_new']=x.get('confirmed_new','no')
        y['confirmed_passage']=x.get('confirmed_passage','no')
        new_items.append(y)
    candidate=a.register.with_name('TRACK-MIX-candidate.tsv')
    with candidate.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,delimiter='\t')
        w.writeheader()
        w.writerows([x for x in rows if x['mission']!=mission]+new_items)
    import copy
    calculation=copy.copy(a)
    calculation.register=candidate
    yield_=decide(calculation)
    candidate.replace(a.register)
    d[mission].update(finished=True,end_utc=now(),contributions_new=sum(x['confirmed_new']=='yes' for x in new_items))
    _write_searches(r,d)
    (a.register.parent/'YIELDS.json').write_text(json.dumps(yield_,ensure_ascii=False,indent=2)+'\n')
def finish_dir_search(r,mission,dir):
    p=Path(dir)/'TRACK-MIX-CONTRIBUTIONS.json'
    finish_search(r,mission,json.loads(p.read_text()) if p.exists() else [])
def check_coverage(r):
    d=_load_searches(r)
    p=Path(r)/'log/TRACK-MIX.tsv'
    with p.open(newline='') if p.exists() else __import__('io').StringIO('\t'.join(FIELDS)+'\n') as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    present={x['mission'] for x in rows}
    expected={m for m,x in d.items() if x['finished']}
    if present!=expected:raise ValueError('track mix: finished missions differ from the register: '+', '.join(sorted(present^expected)))
    plan=Path(r)/'MISSION-PLAN.json'
    if plan.exists():
        searches={x['mission'] for x in json.loads(plan.read_text()).get('tasks',[]) if x.get('role') in ('reading','broad','deep_search','cross_check')}
        if searches-set(d):raise ValueError('planned search missions without track mix: '+', '.join(sorted(searches-set(d))))
    general=Path(r)/'MISSIONS.tsv'
    if general.exists():
        with general.open(newline='') as f:missions=list(csv.DictReader(f,delimiter='\t'))
        searches={Path(x['mission']).name for x in missions if x.get('track') in TRACKS or 'search:' in x.get('detail','')}
        if searches-set(d):raise ValueError('search missions without track mix: '+', '.join(sorted(searches-set(d))))
    if p.exists():decide(_parameters(r))
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1] in ('prepare','finish','check'):
        p=Parser(description='Track mix cycle: prepare/finish/check')
        p.add_argument('action')
        p.add_argument('campaign',type=Path)
        p.add_argument('mission',nargs='?')
        p.add_argument('contributions',nargs='?',type=Path)
        p.add_argument('--track',choices=TRACKS)
        p.add_argument('--reason',default='')
        a=p.parse_args()
        try:
            if a.action=='prepare':prepare_search(a.campaign,a.mission,a.track,a.reason)
            elif a.action=='finish':finish_search(a.campaign,a.mission,json.loads(a.contributions.read_text()) if a.contributions else [])
            else:check_coverage(a.campaign)
        except (OSError,ValueError,TypeError,KeyError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
    else:raise SystemExit(main())
