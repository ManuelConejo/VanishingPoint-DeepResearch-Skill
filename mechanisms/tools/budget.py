#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Check a mission plan BEFORE starting, without launching agents. budget.py PLAN.json --budget N. JSON: {"tasks": [{"id": "...", "role": "tally", "object": "D1", "mission": "batch1", "reducible": false}, ...]}. Every task is explicit. A mission may cover several objects for permitted roles, within protocol-verified reading/duration bounds. A reserve is also a mission. Return 0 achievable, 2 budget exceeded (reductions to decide), 1 forbidden plan. Volumes are required for a campaign; see MISSION-BUDGET.md. --count-only is a technical diagnostic without campaign validation.'
import sys, argparse, json, math, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
ROLES={'reading','tally','contradictor','cross_examination','ranking','mapper','triage',
       'triage_check','success_check','writing','variants','addition','review','figures',
       'judge1','judge2','arbiter','grouper_a','grouper_b','deep_search','cross_check','broad',
       'critique1','critique2','reconciliation','support','correction','confirmation', 'trial1','trial2','decoy','trial_judge','reserve'}
BATCHES={'tally','contradictor','cross_examination','ranking','mapper','triage','triage_check',
      'success_check','writing','variants','addition','review','figures','support'}
COMBINATIONS=[{'mapper','triage'}, {'writing','variants'}, {'review','figures'}, {'contradictor','triage_check','success_check'}]
PILOT = ['reading_a','reading_b','reconciliation','contradictor','ranking',
          'cross_examination','trial_tally','reading_fidelity','tally_fidelity', 'extraction','writing','usage','fidelity']
ROLES.update({'fidelity','check_exclusions','handover_tally','handover_support',
              'review_changes','arbiter_review','replay1','replay2','judge_replay'})
ROLES.update('pilot_'+x for x in PILOT)
BATCHES.update({'handover_tally','handover_support','review_changes','correction','confirmation'})
def compute_end(v):
    'Conservative bound: repeat the full tally and one replay, with no hidden merge.'
    def whole(k,minimum=1):
        n=v[k]
        if type(n) is not int or n<minimum:raise ValueError(k+' : whole >= '+str(minimum)+' required')
        return n
    m=whole('mechanisms',0)
    c=whole('pairs',0)
    capacity=whole('max_words_batch')//whole('words_by_sheet')
    if capacity<1:raise ValueError('a sheet does not fit under the batch cap')
    R=math.ceil(m/capacity)
    P=math.ceil(c/whole('pairs_by_batch'))
    f=whole('sheets_by_batch_check')
    authors=v.get('sheets_per_family')
    if authors is not None:
        if not isinstance(authors,dict) or not authors or any(not isinstance(k,str) or not k.strip() or type(n) is not int or n<0 for k,n in authors.items()) or sum(authors.values())!=m:
            raise ValueError('sheets_per_family: integer author volumes totalling mechanisms required')
        K=sum(math.ceil(n/f) for n in authors.values())
    else:K=math.ceil(m/f)
    S=math.ceil(whole('support_pairs',0)/whole('pairs_support_by_batch'))
    if c and not S:raise ValueError('positive support_pairs required with a tally')
    if v['support_pairs']>c:raise ValueError('sample larger than the tally')
    pilots=v['pilot_roles']
    if not isinstance(pilots,list) or len(set(pilots))!=len(pilots) or set(pilots)!=set(PILOT):
        raise ValueError('pilot_roles: all distinct pilot roles required')
    roles=dict(tally=P,handover_tally=P,writing=R,addition=R,correction=R, review_changes=R,review=K,confirmation=K,judge1=1,judge2=1,
               arbiter=1,arbiter_review=1,support=S,handover_support=S, trial1=1,trial2=1,decoy=1,trial_judge=1,replay1=1,replay2=1,judge_replay=1,
               triage_check=1,check_exclusions=1,success_check=1)
    roles.update({'pilot_'+x:1 for x in pilots})
    return dict(missions=sum(roles.values()),roles=roles,capacity_writing=capacity,
                batches=dict(writing=R,tally=P,check=K,support=S), formula='2P + 4R + 2K + 2S + len(pilot_roles) + 14')
def check(tasks,budget):
    errors, groups, ids = [], {}, set()
    if budget<1 or not tasks:raise ValueError('positive budget and tasks required')
    for t in tasks:
        if any(not isinstance(t.get(c),str) or not t[c].strip() for c in ('id','role','object','mission')):
            raise ValueError('non-empty id, role, object and mission required')
        if t['id'] in ids:raise ValueError('duplicate task')
        ids.add(t['id'])
        if t['role'] not in ROLES:raise ValueError('unknown role: '+t['role'])
        if not isinstance(t.get('reducible',False),bool):raise ValueError('reducible must be boolean')
        groups.setdefault(t['mission'],[]).append(t)
    for m,ts in groups.items():
        roles={t['role'] for t in ts}
        if len(roles)>1 and not any(roles<=c for c in COMBINATIONS):
            errors.append(m+' : roles cannot be merged: '+', '.join(sorted(roles)))
        for role in roles-BATCHES:
            if sum(t['role']==role for t in ts)>1:errors.append(m+' : one task per mission for '+role)
    reductions=[dict(mission=m,tasks=[t['id'] for t in ts]) for m,ts in sorted(groups.items()) if all(t.get('reducible',False) for t in ts)]
    missing=max(0,len(groups)-budget)
    return dict(achievable=not errors and not missing,missions=len(groups),budget=budget,missing=missing,
                errors=errors,reduce=reductions if missing else [],
                advice=('Remove at less '+str(missing)+' missions among the reducible, or combine the batches permitted ; '
                         'if that not suffices not, reduce the scope and declare the obligations impossible before departure.') if missing else '')
def check_grain(grains,choices,remaining):
    if type(remaining) is not int or remaining<0:raise ValueError('invalid remaining budget')
    names=[g['name'] for g in grains]
    if len(set(names))!=len(names) or choices not in names:raise ValueError('distinct grains, fine to broad, and a known choice required')
    i=names.index(choices)
    g=grains[i]
    end=compute_end(g['volumes'])
    facts=g.get('roles_already_funded',{})
    need=sum(max(0,n-facts.get(role,0)) for role,n in end['roles'].items())
    return dict(achievable=need<=remaining,grain=choices,missions_end=need,remaining=remaining,
        proposal=names[i+1] if need>remaining and i+1<len(names) else None)
def main():
    p=Parser(description=__doc__)
    p.add_argument('plan',type=Path)
    p.add_argument('--budget',type=int,required=True)
    p.add_argument('--count-only',action='store_true',help='technical diagnostic, does not validate a campaign')
    a=p.parse_args()
    try:
        plan=json.loads(a.plan.read_text())
        d=check(plan['tasks'],a.budget)
        if not a.count_only:
            if 'volumes' not in plan:raise ValueError('volumes required to fund closure; --count-only is technical only')
            end=compute_end(plan['volumes'])
            funded={r:len({t['mission'] for t in plan['tasks'] if t['role']==r}) for r in end['roles']}
            no_funds={r:n-funded[r] for r,n in end['roles'].items() if n>funded[r]}
            minimum=d['missions']+sum(no_funds.values())
            d.update(end=end,no_funds=no_funds,missions_needed=minimum, missing=max(0,minimum-a.budget),achievable=d['achievable'] and not no_funds)
            if no_funds:d['advice']='Closure not funded: add the listed missions; first reduce repos read and additions, never truth checks.'
        else:d['campaign_validation']=False
        if 'grain' in plan:
            grain=check_grain(plan['grains'],plan['grain'],a.budget-plan.get('missions_already_spent',0))
            d['grain']=grain
            d['achievable']=d['achievable'] and grain['achievable']
        print(json.dumps(d,ensure_ascii=False,sort_keys=True))
        return 1 if d['errors'] else 2 if not d['achievable'] else 0
    except (OSError,ValueError,KeyError,TypeError) as e:
        print(json.dumps(dict(errors=[str(e)],achievable=False),ensure_ascii=False))
        return 1
if __name__=='__main__':raise SystemExit(main())
