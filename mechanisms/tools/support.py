#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Sample mechanism-excerpt pairs before writing, without network. support.py draw GRID.tsv DRAW.tsv --seed N [--size 30 per status]; support.py summarise DRAW.tsv OPINIONS.tsv SUMMARY.json [--threshold 0.90]. Opinions: mech_id, excerpt_id, opinion (supports/weak/does not support), reason, additions. The threshold covers present pairs; other statuses are diagnostic, with opinion by status breakdown. A legacy draw without status is treated as present. rc=2 below threshold or for any does not support: correct listed pairs then recheck.'
import sys, argparse, hashlib, math, random, json, tempfile, os, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, Path
from common_v4 import write_json, write_tsv, read_tsv
from tally import type_status
from diagnostics import diagnostics
from support_folder import MAX_TREE_BYTES, SECONDS_PER_PAIR, FALLBACK
SAMPLE_SIZE, SUPPORT_THRESHOLD, FIELDS = 30, 0.9, ['mech_id', 'excerpt_id']
OPINION, CONTEXT_WINDOW = ('supports', 'weak', 'does not support'), 40
QUESTIONS = { 'present': 'Does the excerpt and its context show the procedure actually executed by the code?',
    'partial': 'Does the excerpt and its context show both what is coded and what is missing?',
    'prescribed': 'Does the text request this procedure without claiming that it is executed?',
    'contrary': 'Does the excerpt and its context show a procedure contradicting this mechanism?', }
def effective(r):
    return type_status(r) if 'kind' in r and 'read_by_program' in r else r['status']
def case_ids(r):
    text=r.get('case_ids','')
    return json.loads(text) if text.startswith('[') else [x for x in text.split(';') if x]
def coverage(grid,draw):
    population={(x['mech_id'],x['excerpt_id'],effective(x)) for x in grid if x['excerpt_id']}
    sampled={(x['mech_id'],x['excerpt_id'],x.get('status','present')) for x in draw}
    case_sampled={(c,x['mech_id'],x['excerpt_id'],x.get('status','present')) for x in draw for c in case_ids(x)}
    cases_not_checked=[dict(case_id=x['case_id'],mech_id=x['mech_id'],excerpt_id=x['excerpt_id'],status=effective(x)) for x in grid if x.get('case_id') and x['excerpt_id'] and (x['case_id'],x['mech_id'],x['excerpt_id'],effective(x)) not in case_sampled]
    return dict(present_mechanisms_not_checked=sorted({m for m,e,st in population if st=='present'}-{m for m,e,st in sampled if st=='present'}),population=len(population),sampled=len(population & sampled),cases_not_checked=cases_not_checked,
        not_checked=[dict(mech_id=m,excerpt_id=e,status=s) for m,e,s in sorted(population-sampled)])
def scope_opinion(draw,opinion,claims):
    statuses={(x['mech_id'],x['excerpt_id']):effective(x) for x in draw}
    declarations={(x['mech_id'],x['excerpt_id'],x['status']) for x in claims}
    checks={(x['mech_id'],x['excerpt_id']):x['opinion'] for x in opinion}
    bad={r['mech_id'] for r in opinion if r['opinion']=='does not support'}
    sampled={m for (m,e),st in statuses.items() if st!='present' and checks.get((m,e))=='supports' and not any(mm==m and ss=='present' for (mm,ee),ss in statuses.items())}
    for (m,e),st in statuses.items():
        if st=='present' or (m,e,st) in declarations:
            if (m,e) in checks:sampled.add(m)
            if checks.get((m,e)) not in (None,'supports'):bad.add(m)
    for m,e,st in declarations:
        if statuses.get((m,e))!=st or checks.get((m,e))!='supports':bad.add(m)
    return bad,sampled
def choose_definitions(root,explicit=None):
    paths=[explicit] if explicit else [Path(root)/n for n in ('tally/MECHANISMS.tsv','mechanisms/CATALOGUE.tsv','mechanisms/MECHANISM-CANDIDATES.tsv','judgment/CANDIDATES.tsv')]
    refused=[]
    for p in paths:
        if p is None or not p.is_file():continue
        rows=read_tsv(p,[])
        if rows and any(k in rows[0] for k in ('definition','definition','neutral_description')) and any(k in rows[0] for k in ('mech_id','id')):
            return p,('fallback on '+str(p)+' ; without a definition column: '+', '.join(refused)) if refused else ''
        refused.append(str(p))
    raise ValueError('definitions absent or without a column: '+', '.join(refused))
def sample(statuses,size,seed):
    if size<1:raise ValueError('size positive required')
    rng, draw = random.Random(seed), []
    for st in ('present','prescribed','partial','contrary'):
        population=sorted(c for c in statuses if statuses[c]==st)
        if st=='present':
            groups={m:[c for c in population if c[0]==m] for m in sorted({m for m,e in population})}
            first=[rng.choice(groups[m]) for m in rng.sample(sorted(groups),min(size,len(groups)))]
            rest=[c for c in population if c not in first]
            draw.extend(first+rng.sample(rest,min(size-len(first),len(rest))))
        else:draw.extend(rng.sample(population,min(size,len(population))))
    return draw
def contextualise(a,lines,pair_count):
    from check_excerpts import Corpus,read_excerpts,RANGE,normalise,repair_source
    from _tools2 import git_lines,relative
    excerpts=read_excerpts(a.excerpts,a.max_bytes,a.max_lines)
    index, result = {x['excerpt_id']: x for x in excerpts}, {}
    final=a.output.with_name(a.output.stem+'-check').absolute()
    if a.output.exists():raise ValueError('output existing ; destination new required')
    suffix=2
    while final.exists():
        final=a.output.with_name(a.output.stem+'-check-v'+str(suffix)).absolute()
        suffix+=1
    with tempfile.TemporaryDirectory(prefix='context-support-') as home:
        work=Path(home)/'check'
        work.mkdir()
        corpus=Corpus(a,home)
        def passage(ident):
            x=index.get(ident)
            if not x:raise ValueError(diagnostics(a.excerpts,1,ident,'excerpt absent','add its passage and restore its frozen source'))
            try:
                files=corpus.load(x['source_id'])
                path=relative(x['path'])
                content=git_lines(files[path])
                line_range=RANGE.fullmatch(x['lines'])
                if not line_range:raise ValueError('invalid range')
                start,end=int(line_range[1]),int(line_range[2] or line_range[1])
                if start>end or end>len(content) or not normalise(x['text']) or normalise(x['text']) not in normalise('\n'.join(content[start-1:end])):raise ValueError('excerpt absent of the range')
                bottom,top=max(1,start-a.context_window),min(len(content),end+a.context_window)
                return dict(excerpt_id=ident,source_id=x['source_id'],path=path,lines=x['lines'],text=x['text'],
                    range_context=f'{bottom}-{top}',passage='\n'.join(f'{n}\t{content[n-1]}' for n in range(bottom,top+1)))
            except (OSError,ValueError,KeyError,Refusal) as e:
                raise ValueError(diagnostics(a.excerpts,x['_line'],x['source_id']+'/'+x['path'],str(e), repair_source(e))) from None
        for m,e in pair_count:
            c=passage(e)
            case={x.get('case_id') for x in lines if x['mech_id']==m and x['excerpt_id']==e}
            linked=[x for x in lines if x['mech_id']==m and x.get('case_id') in case]
            others={x['excerpt_id'] for x in linked if x['excerpt_id'] and x['excerpt_id']!=e}
            others.update(i.strip() for x in linked for i in x.get('associated_excerpts','').split(';') if i.strip() and i.strip()!=e)
            others=sorted(others)
            c.update(context_window=a.context_window,other_excerpts=[passage(i) for i in others])
            result[m,e]=c
        a.selection_aliases={}
        for row in lines:
            excerpt=index.get(row['excerpt_id'])
            if excerpt and row.get('case_id'):a.selection_aliases.setdefault(excerpt['source_id'],set()).add(row['case_id'])
        definitions=a.definitions
        if definitions is None or not definitions.is_file():
            raise ValueError('mechanism definitions absent: supply --definitions or tally/MECHANISMS.tsv')
        definition_rows=read_tsv(definitions,[])
        id_col='mech_id' if 'mech_id' in definition_rows[0] else 'id'
        def_col=next((k for k in ('definition','definition','neutral_description') if k in definition_rows[0]),None)
        if def_col is None:raise ValueError('definition column absent: '+str(definitions))
        index_def={x[id_col]:x[def_col] for x in definition_rows}
        if any(not index_def.get(m,'').strip() for m,e in pair_count):raise ValueError('missing definition for a sampled mechanism')
        write_tsv(work/'MECHANISMS.tsv',['mech_id','definition'],[dict(mech_id=m,definition=index_def[m]) for m in sorted({m for m,e in pair_count})])
        trees={}
        for m,e in pair_count:
            c=result[m,e]
            c['SECONDS_PER_PAIR']=a.seconds_per_pair
            c['check_mode']='text'
            if effective(next(x for x in lines if x['mech_id']==m and x['excerpt_id']==e))!='present':continue
            source=c['source_id']
            reason=a.no_tree or ('text source without a repo tree' if corpus.sources[source][0]!='repo' else '')
            if reason:
                c.update(check_mode='window only',reason_without_tree=reason)
                continue
            if source not in trees:
                from support_folder import prepare_tree
                paths={z['path'] for v in result.values() for z in [v,*v['other_excerpts']] if z['source_id']==source}
                trees[source]=prepare_tree(corpus,source,paths,a,work,final)
                manifest=work/'trees'/(source+'.json')
                write_json(manifest,trees[source])
                description=trees[source]
                trees[source]=dict(source=os.path.relpath(final/'trees'/(source+'.json'),a.output.parent.absolute()),sha256=hashlib.sha256(manifest.read_bytes()).hexdigest())
                trees[source]['tree_limit']=dict(mode=description['mode'],omitted=description['omitted'],repo_bytes=description['repo_bytes'],provided_bytes=description['provided_bytes'],limit=description['limit'])
            c.update(check_mode='frozen repo',tree={k:v for k,v in trees[source].items() if k!='tree_limit'})
            if trees[source]['tree_limit']['omitted']:c['tree_limit']=trees[source]['tree_limit']
        refs=[dict(source=p,sha256=v) for p,v in sorted(corpus.evidence.items())]
        import base64
        evidence=work/'evidence'
        evidence.mkdir()
        copies=[]
        for ref in refs:
            name=ref['sha256']+'.json'
            target=evidence/name
            if not target.exists():
                write_json(target,dict(original_sha256=ref['sha256'],content_base64=base64.b64encode(Path(ref['source']).read_bytes()).decode('ascii')))
            copies.append(dict(source='evidence/'+name,sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
        def_ref=dict(source='MECHANISMS.tsv',sha256=hashlib.sha256((work/'MECHANISMS.tsv').read_bytes()).hexdigest())
        write_json(work/'SOURCES.json',dict(sources=copies,definitions=def_ref))
        reference=dict(source=os.path.relpath(final/'SOURCES.json',a.output.parent.absolute()),sha256=hashlib.sha256((work/'SOURCES.json').read_bytes()).hexdigest())
        root=a.grid.parent.parent if a.grid.parent.name=='tally' else a.grid.parent
        private=root.parent/(root.name+'-private-sources')/(final.name+'.json')
        private.parent.mkdir(parents=True,exist_ok=True)
        write_json(private,dict(sources=refs))
        origin=dict(source=str(private.absolute()),sha256=hashlib.sha256(private.read_bytes()).hexdigest())
        check=[]
        for (m,e),c in result.items():
            c['sources']=[reference]
            c['definitions']='MECHANISMS.tsv'
            public=json.loads(json.dumps(c))
            public.pop('original_sources',None)
            public['sources']=[dict(reference,source='SOURCES.json')]
            if 'tree' in public:public['tree']['source']='trees/'+c['source_id']+'.json'
            row=next(x for x in lines if x['mech_id']==m and x['excerpt_id']==e)
            check.append(dict(mech_id=m,excerpt_id=e,status=effective(row),question=QUESTIONS[effective(row)],context=json.dumps(public,ensure_ascii=False)))
        write_tsv(work/'SAMPLE.tsv',['mech_id','excerpt_id','status','question','context'],check)
        import shutil
        final.parent.mkdir(parents=True,exist_ok=True)
        shutil.copytree(work,final)
    return result
def pairs(lines):
    pair_count=[(r['mech_id'],r['excerpt_id']) for r in lines]
    if any(not m.strip() or not e.strip() for m,e in pair_count):raise ValueError('pair empty')
    if len(set(pair_count)) != len(pair_count):raise ValueError('duplicate pair')
    return set(pair_count)
def compute(draw,opinion,threshold):
    if not math.isfinite(threshold) or not 0<=threshold<=1:raise ValueError('invalid threshold')
    expected=pairs(draw)
    if pairs(opinion)!=expected:raise ValueError('opinion missing or outside the draw')
    if any(r['opinion'] not in OPINION or not r['reason'].strip() for r in opinion):raise ValueError('invalid opinion or reason')
    statuses={(r['mech_id'],r['excerpt_id']):r.get('status','present') for r in draw}
    if any(st not in ('present','partial','prescribed','contrary') for st in statuses.values()):raise ValueError('invalid draw status')
    breakdown={st:{av:0 for av in OPINION} for st in sorted(set(statuses.values()))}
    for r in opinion:breakdown[statuses[(r['mech_id'],r['excerpt_id'])]][r['opinion']]+=1
    present=[r for r in opinion if statuses[(r['mech_id'],r['excerpt_id'])]=='present']
    supports=sum(r['opinion']=='supports' for r in present)
    part=supports/len(present) if present else None
    touched=sorted({r['mech_id'] for r in present if r['opinion']!='supports'})
    summary=dict(supports=supports,total=len(present),share_supporting=part,SUPPORT_THRESHOLD=threshold,
               touched=touched,redo=touched if part is not None and part<threshold else [],
               by_status={st:dict(supports=vs['supports'],sampled=sum(vs.values())) for st,vs in breakdown.items()},
               breakdown=breakdown,share_supporting_all=sum(r['opinion']=='supports' for r in opinion)/len(opinion),
               reserve='no present pairs: threshold cannot be computed' if not present else 'threshold over present pairs only')
    fallbacks=[r for r in draw if r.get('status','present')=='present' and
            (not r.get('context') or json.loads(r['context']).get('check_mode','window only')=='window only')]
    summary['check_limits']=[FALLBACK] if fallbacks else []
    summary['reduced_trees']=[dict(mech_id=r['mech_id'],excerpt_id=r['excerpt_id'],**json.loads(r['context'])['tree_limit']) for r in draw if r.get('context') and json.loads(r['context']).get('tree_limit')]
    def pieces(value):
        return [dict(mech_id=r['mech_id'],excerpt_id=r['excerpt_id'],status=statuses[r['mech_id'],r['excerpt_id']],reason=r['reason']) for r in opinion if r['opinion']==value]
    false=pieces('does not support')
    summary.update(threshold_met=part is not None and part>=threshold,
        incomplete_evidence=pieces('weak'),false_tallies_or_overbroad_mechanisms=false, pairs_to_redo=false,
        redo=sorted(set(summary['redo'])|{r['mech_id'] for r in false}), touched=sorted(set(touched)|{r['mech_id'] for r in false}))
    return summary
def main():
    p=Parser(description=__doc__)
    cmd=p.add_subparsers(dest='cmd',required=True)
    t=cmd.add_parser('draw')
    t.add_argument('grid',type=Path)
    t.add_argument('output',type=Path)
    t.add_argument('--definitions',type=Path,help='mechanism definitions; defaults to tally/MECHANISMS.tsv or mechanisms/CATALOGUE.tsv')
    t.add_argument('--excerpts',type=Path)
    t.add_argument('--repos',type=Path)
    t.add_argument('--pages',type=Path)
    t.add_argument('--context-window',type=int,default=CONTEXT_WINDOW)
    from _tools2 import positive
    t.add_argument('--max-tree-bytes',type=positive,default=MAX_TREE_BYTES)
    t.add_argument('--seconds-per-pair',type=positive,default=SECONDS_PER_PAIR)
    t.add_argument('--no-tree',metavar='REASON',help='workstation cannot transmit a tree; explicit reason required')
    t.add_argument('--selections',type=Path,help='source_id.txt lists of the share read; defaults to topic selections/')
    t.add_argument('--draw-only',action='store_true',help='technical draw without a checker folder; forbidden for fact classes')
    from _tools2 import options_table,options_git
    from _archives41 import options_archive
    options_table(t)
    options_git(t)
    options_archive(t)
    t.add_argument('--max-sources',type=int,default=1000)
    t.add_argument('--max-corpus-bytes',type=int,default=__import__('check_excerpts').MAX_CORPUS_BYTES)
    t.add_argument('--seed',type=int,required=True)
    t.add_argument('--size',type=int,default=SAMPLE_SIZE)
    b=cmd.add_parser('summary')
    b.add_argument('draw',type=Path)
    b.add_argument('opinion',type=Path)
    b.add_argument('output',type=Path)
    b.add_argument('--grid',type=Path,help='current grid for counting added or modified pairs')
    b.add_argument('--threshold',type=float,default=SUPPORT_THRESHOLD)
    a=p.parse_args()
    try:
        if a.cmd=='draw':
            if a.size<1:raise ValueError('SAMPLE_SIZE strictly positive required')
            lines=read_tsv(a.grid,['mech_id','excerpt_id','status'])
            from tally import refuse_briefs_partial
            refuse_briefs_partial(lines,a.grid)
            if any(';' in x.get('case_id','') for x in lines):raise ValueError('semicolon forbidden in case_id')
            statuses={}
            for r in lines:
                if not r['excerpt_id'].strip():continue
                st=type_status(r) if 'kind' in r and 'read_by_program' in r else r['status']
                if st not in ('present','partial','prescribed','contrary'):raise ValueError('invalid status for an excerpt')
                key=(r['mech_id'],r['excerpt_id'])
                if key in statuses and statuses[key]!=st:raise ValueError('pair has differing statuses: separate the tallies')
                statuses[key]=st
            pair_count=sorted(statuses)
            if not pair_count or any(not m.strip() for m,e in pair_count):raise ValueError('none pair complete')
            draw=sample(statuses,a.size,a.seed)
            if a.context_window<0:raise ValueError('non-negative context window required')
            root=a.grid.parent.parent if a.grid.parent.name=='tally' else a.grid.parent
            a.excerpts=a.excerpts or root/'EXCERPTS.tsv'
            a.repos=a.repos or root/'repos'
            a.pages=a.pages or root/'pages'
            a.selections=a.selections or root/'selections'
            a.definitions,reason=choose_definitions(root,a.definitions) if not a.draw_only else (None,'')
            if reason:print(reason,file=sys.stderr)
            if a.no_tree is not None and not a.no_tree.strip():raise ValueError('reason of fallback empty')
            if not a.draw_only:
                from tally import refuse_partial_doc
                from check_excerpts import read_excerpts
                if any('kind' in x for x in lines):refuse_partial_doc(lines,{x['excerpt_id']:x for x in read_excerpts(a.excerpts,a.max_bytes,a.max_lines)})
            contexts={} if a.draw_only else contextualise(a,lines,draw)
            write_tsv(a.output,FIELDS+['status','seed','size_requested','population','grid_sha256','question','context','case_ids'],
                [dict(mech_id=m,excerpt_id=e,status=statuses[(m,e)],question=QUESTIONS[statuses[m,e]],case_ids=';'.join(sorted({x['case_id'] for x in lines if x.get('case_id') and x['mech_id']==m and x['excerpt_id']==e})),context=json.dumps(contexts[m,e],ensure_ascii=False) if contexts else '',grid_sha256=hashlib.sha256(a.grid.read_bytes()).hexdigest(),seed=a.seed,size_requested=a.size,population=sum(st==statuses[(m,e)] for st in statuses.values())) for m,e in draw])
            print(len(draw),'pairs on',len(pair_count),'; unchecked present mechanisms:',len(coverage(lines,[dict(mech_id=m,excerpt_id=e,status=statuses[m,e]) for m,e in draw])['present_mechanisms_not_checked']))
            return 0
        if not math.isfinite(a.threshold) or not 0<=a.threshold<=1:raise ValueError('SUPPORT_THRESHOLD must be between 0 and 1')
        draw=read_tsv(a.draw,FIELDS)
        opinion=read_tsv(a.opinion,FIELDS+['opinion','reason'])
        summary=compute(draw,opinion,a.threshold)
        summary.update(sha256_draw=hashlib.sha256(a.draw.read_bytes()).hexdigest(),
                     sha256_opinion=hashlib.sha256(a.opinion.read_bytes()).hexdigest(), grid_sha256=draw[0].get('grid_sha256'))
        if a.grid:summary['coverage']=coverage(read_tsv(a.grid,['mech_id','excerpt_id','status']),draw)
        write_json(a.output,summary)
        for st,v in summary['by_status'].items():print(st+f" : {v['supports']}/{v['sampled']} supports/sampled")
        for limit in summary['check_limits']:print(limit)
        print('Validation of set : '+('threshold reached' if summary['threshold_met'] else 'threshold not reached or not computable'))
        print('Incomplete evidence (weak):',len(summary['incomplete_evidence']))
        print('False tally or overly broad mechanism (does not support):',len(summary['pairs_to_redo']))
        print(f"{summary['supports']}/{summary['total']} supported present pairs; share="+str(summary['share_supporting'])+' ; tallies to repeat: '+', '.join(summary['redo']))
        return 2 if summary['redo'] else 0
    except (OSError,ValueError,KeyError,Refusal) as e:
        print('REFUSED :',str(e),file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
