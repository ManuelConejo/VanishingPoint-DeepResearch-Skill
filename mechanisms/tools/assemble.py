#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"Usage: assemble.py SOURCE DESTINATION --report REPORT.md [--register SOURCES.tsv] [--writer-pieces DIR] [--writer-outputs LIST.txt] [--queue QUEUE.tsv] [--final] [--steps STEPS.json]. Input: text package with INDEX.md, sheets/ and annexes; legacy flat E-*.md/MECHANISM-*.md sheets are placed under sheets/. Parse template YAML with the standard library only. Output: checked copy preserving folders; report outside the package. Reject invalid sections, YAML, relations or local links; empty index or author text over 6000 words; public citations absent from supplied evidence. Missing register entries are reservations, or errors with --strict-register. Normalise URL anchors without altering the copy; accept bulleted definitions. Reject [S1–S2] ranges: use [S1], [S2]. LIST.txt contains relative paths of this writer's productions: check the whole package structurally, but compare only these productions with their evidence. Without a list, compare all Markdown text. Limits: simple Markdown links and [S1] references, no HTML or visual rendering; check # anchors while reading. An identifier proves neither reading nor fidelity. No domain JSONL or generated co-occurrences. Validate EVERYTHING before copying; reject differing overwrites and extra stale destination files. Retry into a new folder after correction. --queue adds class navigation and sheets by class and alphabetical name. Discarded and contested support classes have no sheet file; reasons are separate. --final with --queue requires a checked E-* sheet for each retained item, in addition to the descriptor. --final requires a non-empty product or skipped/<step>.md according to STEPS.json, shared with notices and tests. --steps JSON {step: [patterns]} overrides that mapping. Structural and truth checks use attached evidence."
import sys, argparse, csv, hashlib, json, pathlib, re, shutil, urllib.parse
sys.dont_write_bytecode=True
MAX_INDEX_WORDS=6000
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from common_v4 import check_no_rank
from diagnostics import diagnostics
from assembly_v4 import add_to_queue, check_steps, yaml_of_template, no_code
p=Parser(description=__doc__)
p.add_argument('source',type=pathlib.Path)
p.add_argument('destination',type=pathlib.Path)
p.add_argument('--report',required=True,type=pathlib.Path)
p.add_argument('--register',type=pathlib.Path)
p.add_argument('--campaign',type=pathlib.Path,help='work campaign; defaults to the guide parent, otherwise SOURCE')
p.add_argument('--strict-register',action='store_true')
p.add_argument('--max-words',type=int)
p.add_argument('--max-sheets',type=int)
p.add_argument('--max-index-words',type=int,default=MAX_INDEX_WORDS)
p.add_argument('--writer-pieces',type=pathlib.Path)
p.add_argument('--writer-outputs',type=pathlib.Path)
p.add_argument('--grid',type=pathlib.Path,help='check Seen in tables against the grid, including notes')
p.add_argument('--queue',type=pathlib.Path)
p.add_argument('--final',action='store_true')
p.add_argument('--steps',type=pathlib.Path)
a=p.parse_args()
if a.steps and not a.final: p.error('--steps requires --final')
for q in (a.source.absolute(),a.destination.absolute(),a.report.absolute()):
    if any(v.is_symlink() for v in (q,*q.parents)): p.error('linked path forbidden')
src=a.source.resolve()
dst=a.destination.absolute()
report=a.report.absolute()
if dst==src or dst.is_relative_to(src) or src.is_relative_to(dst): p.error('distinct, non-nested folders required')
if report.is_relative_to(src) or report.is_relative_to(dst): p.error('report outside source/destination')
if report.with_name(report.name+'.json').exists():
    print('REFUSED : '+diagnostics(report.with_name(report.name+'.json'),1,'receipt','existing receipt','choose a new report; preserve the old one in retired/'),file=sys.stderr)
    raise SystemExit(1)
campaign=a.campaign or (src.parent if src.name=='guide' else src)
source_raw=src
sources_raw={q.relative_to(src).as_posix():hashlib.sha256(q.read_bytes()).hexdigest() for q in src.rglob('*') if q.is_file() and not q.is_symlink()}
from package import make_portable
try:src=make_portable(src)
except (OSError,ValueError,TypeError) as e:
    print('REFUSED: package cannot be transported: '+str(e),file=sys.stderr)
    raise SystemExit(1)
fields=['id','title','type','mechanism','step','evidence','backing_kind','backing_producer','transposition','cost','sheet_status','request','goes_with','can_replace','in_tension_with']
sections=['When to apply it','What to do','Known parameters','What is measured','What makes it fail','Assess its usefulness locally','Sources']
values={'type':{'practice','to-avoid'},'evidence':{'measured by a third party','measured by the authors','declared','described','prescribed','transposed','built'},'backing_kind':{'measure with protocol','declaration','description','prescription'},'backing_producer':{'authors','third_party','not applicable'},'cost':{'weak','medium','strong','not established'},'sheet_status':{'provisional','completed','checked with reservations','checked'}}
relation_fields, errors, warnings, files = ['request', 'goes_with', 'can_replace', 'in_tension_with'], [], [], {}
texts, sheets = {}, {}
def identifiers(t):
    out=set(re.findall('\\bW\\d+\\b',t))
    out.update('doi:'+m.rstrip('.,;)]}').lower() for m in re.findall('\\b10\\.\\d{4,9}/[^\\s<>|]+',t,re.I))
    out.update('arxiv:'+m.lower() for m in re.findall('(?:arxiv\\.org/(?:abs|pdf|html)/|arxiv:)(\\d{4}\\.\\d{4,5}(?:v\\d+)?)',t,re.I))
    out.update(urllib.parse.urldefrag(u.rstrip('.,;)]}'))[0] for u in re.findall('https?://[^\\s<>|]+',t) if not re.search('doi\\.org|openalex\\.org|arxiv\\.org',u,re.I))
    return out
for f in sorted(src.rglob('*')):
    if f.is_symlink():
        errors.append('link symbolic : '+str(f.relative_to(src)))
        continue
    if not f.is_file(): continue
    rel=f.relative_to(src)
    tree_check=(len(rel.parts)>3 and rel.parts[0]=='tally' and rel.parts[1].endswith('-check') and rel.parts[2]=='repos')
    if f.suffix.lower() not in ('.md','.tsv','.txt','.json','.jsonl') and not tree_check:
        errors.append('non-text file: '+str(rel))
        continue
    if any(x.casefold() in ('private','private') for x in rel.parts):
        errors.append('private area in the package')
        continue
    if len(rel.parts)==1 and (f.name.startswith('E-') or f.name.startswith('MECHANISM-')): rel=pathlib.Path('sheets')/rel
    if rel in files:
        errors.append('collision : '+str(rel))
        continue
    txt=f.read_text(encoding='utf-8')
    from package import absolute_paths
    if absolute_paths(txt):errors.append(str(rel)+' : absolute workstation path forbidden')
    if f.suffix.lower() == '.json':
        try: json.loads(txt)
        except ValueError: errors.append('Invalid JSON: '+str(rel))
    if not txt.strip(): errors.append('empty file: '+str(rel))
    files[rel]=f
    texts[rel]=txt
    if f.suffix=='.md' and f.stem.startswith('E-'):
        try:
            m=re.match('\\A---\\r?\\n(.*?)\\r?\\n---\\r?\\n',txt,re.S)
            if not m: raise ValueError('YAML initial absent')
            y=yaml_of_template(m[1])
            if not isinstance(y,dict): raise ValueError('YAML is not an object')
            if y.get('id')!=f.stem: errors.append(str(rel)+': id differs from the name')
            if y.get('id') in sheets: errors.append('duplicate id: '+str(y.get('id')))
            sheets[y.get('id')]=(rel,y)
            for k in fields:
                if k not in y: errors.append(str(rel)+': field absent '+k)
                elif k in relation_fields:
                    if not isinstance(y[k],list) or not all(isinstance(v,str) for v in y[k]): errors.append(str(rel)+': list expected '+k)
                elif not isinstance(y[k],str) or not y[k].strip(): errors.append(str(rel)+': non-empty text expected '+k)
            origin=y.get('writing_origin','agent')
            if origin not in ('agent','orchestrator'):errors.append(str(rel)+': invalid writing_origin')
            if origin=='orchestrator' and 'built by the orchestrator' not in txt.casefold():
                errors.append(str(rel)+': mention built by the orchestrator absent')
            for k,v in values.items():
                if not isinstance(y.get(k),str) or y[k] not in v: errors.append(str(rel)+': invalid value '+k)
            titles=[s.replace('’',"'").strip() for s in re.findall('^## (.+)$',txt,re.M)]
            pos=[titles.index(s) if s in titles else -1 for s in sections]
            if -1 in pos or pos!=sorted(pos): errors.append(str(rel)+': missing or unordered sections')
        except Exception as e: errors.append(str(rel)+': '+type(e).__name__+' '+str(e)[:100])
for ident,(rel,y) in sheets.items():
    for k in relation_fields:
        if isinstance(y.get(k),list):
            for v in y[k]:
                if isinstance(v,str) and v not in sheets:
                    number=texts[rel][:texts[rel].find(v,texts[rel].find(k+':'))].count('\n')+1
                    errors.append(diagnostics(rel,number,v,'relation absent','correct the relation or attach the targeted sheet'))
    mech=y.get('mechanism')
    if isinstance(mech,str) and not any(q.stem in (mech,'MECHANISM-'+mech) for q in files): errors.append(str(rel)+': mechanism absent '+mech)
if a.final and not a.queue and (src/'QUEUE.tsv').exists():a.queue=src/'QUEUE.tsv'
if a.grid:
    from check_sheets import check as check_sheets
    try: errors.extend(check_sheets(src/'sheets',a.grid))
    except (OSError,ValueError,TypeError) as e: errors.append('Seen in : '+str(e))
text_author=texts.get(pathlib.Path('INDEX.md'),'')
words_author=len(text_author.split())
if a.queue:
    try: add_to_queue(a.queue,files,texts,sheets,require_sheets=a.final)
    except (OSError,ValueError,TypeError) as e: errors.append('classified queue: '+str(e))
if a.queue:
    try:
        from compare import check as compare
        description=src/'SYSTEM.md'
        comparison=src/'COMPARISON.tsv'
        if description.exists():
            lines=compare(a.queue,description,comparison)
            without_sheet={x['mechanism'] for x in __import__('common_v4').read_queue(a.queue) if x['class'] in ('support contested','discarded')}
            absent=sorted((x for x in lines if x['status']=='absent' and x['observed_defect'] and x['mech_id'] not in without_sheet),key=lambda x:x['mech_id'])
            addition='System comparison: done against the description.\n\n'+''.join('- '+x['mech_id']+' : '+x['observed_defect']+'\n' for x in absent)
        else:
            if comparison.exists():raise ValueError('comparison without description')
            addition='System comparison: not done (description not supplied).\n'
            if re.search('where to start|try first|priorit[y]|to try first',text_author,re.I):raise ValueError('starting advice without a system description')
        q=files[pathlib.Path('INDEX.md')]
        t=(addition+'\n'+texts[pathlib.Path('INDEX.md')]) if description.exists() else (texts[pathlib.Path('INDEX.md')]+'\n'+addition)
        q.write_text(t,encoding='utf-8')
        texts[pathlib.Path('INDEX.md')]=t
    except (OSError,ValueError,TypeError,KeyError) as e:errors.append('comparison : '+str(e))
if a.final:
    if not (src/'SYSTEM.md').exists():
        marker='[DECL:comparison:not done]'
        if re.search('where to start|try first|priorit[y]|to try first',text_author,re.I):
            errors.append('comparison: starting advice without a system description')
        import tempfile
        work=pathlib.Path(tempfile.mkdtemp(prefix='comparison-not-done-'))
        additions={pathlib.Path('INDEX.md'):texts.get(pathlib.Path('INDEX.md'),'')+'\n'+marker+' Description not supplied; system comparison not done.\n',
                pathlib.Path('skipped/comparison.md'):marker+' Reason: description not supplied. Effect: no starting advice. Handover: supply the description, then compare.\n'}
        for rel,t in additions.items():
            q=work/rel
            q.parent.mkdir(parents=True,exist_ok=True)
            q.write_text(t,encoding='utf-8')
            files[rel]=q
            texts[rel]=t
    try:
        from final_state import final_check as check_state_final
        check_state_final(campaign,src,source_raw)
    except (OSError,ValueError,TypeError,KeyError) as e:errors.append(diagnostics(src,1,'final state',str(e),'compute the summary, assemble, close then copy the handover'))
    from truth import final_check
    errors.extend(final_check(src,a.queue))
    try: errors.extend(check_steps(files,texts,a.steps))
    except (OSError,ValueError,TypeError) as e: errors.append('steps: '+str(e))
from clock import check_messages
try:check_messages(src)
except (OSError,ValueError) as e:errors.append('clock : '+str(e))
register, selection = identifiers(a.register.read_text(encoding='utf-8')) if a.register else None, None
if a.writer_outputs:
    if not a.writer_pieces: p.error('--writer-outputs requires --writer-pieces')
    selection=set()
    for l in a.writer_outputs.read_text(encoding='utf-8').splitlines():
        if not l.strip(): continue
        q=pathlib.Path(l.strip())
        if q.is_absolute() or '..' in q.parts or q not in files: p.error('production absent/outside package : '+l)
        selection.add(q)
    if not selection: p.error('list of productions empty')
pieces=None
if a.writer_pieces:
    corpus=[]
    for f in a.writer_pieces.rglob('*'):
        if f.is_symlink(): p.error('linked evidence forbidden')
        if f.is_file() and f.suffix.lower() in ('.md','.tsv','.txt'): corpus.append(f.read_text(encoding='utf-8'))
    pieces=identifiers('\n'.join(corpus))
for rel,txt in texts.items():
    if rel.name in ('QUEUE.tsv','INDEX.md','LIST-BY-CLASS.md','RANKED-LIST.md') or rel.parent==pathlib.Path('sheets') or rel.stem.startswith(('E-','MECHANISM-')):
        try:check_no_rank(no_code(txt))
        except ValueError as e:errors.append(str(rel)+': '+str(e))
    if rel.suffix!='.md': continue
    links_txt = no_code(txt)
    for link in re.finditer('\\[[^\\]]*\\]\\(([^)]+)\\)',links_txt):
        number=links_txt.count('\n',0,link.start())+1
        target=link[1].strip().strip('<>')
        u=urllib.parse.urlsplit(target)
        if u.scheme or not u.path: continue
        virtual_root=pathlib.Path('/package-check')
        path=(virtual_root/rel.parent/urllib.parse.unquote(u.path)).resolve()
        if not path.is_relative_to(virtual_root):
            errors.append(str(rel)+': link outside package '+target)
            continue
        key=path.relative_to(virtual_root)
        dirs={r.parent for r in files}
        dirs.update(parent for r in files for parent in r.parents)
        if key not in files and key not in dirs and not (src/key).is_dir(): errors.append(diagnostics(rel,number,target,'link absent','correct the path or attach the targeted file or folder'))
        if u.fragment: warnings.append(str(rel)+': anchor to check '+target)
    if re.search('\\[S\\d+\\s*[–—-]\\s*S?\\d+\\]',txt): errors.append(str(rel)+': source range forbidden; write each [Sn]')
    citations=set(re.findall('\\[S\\d+\\]',txt))
    for citation in citations:
        if not re.search('^\\s*(?:[-*+]\\s+)?'+re.escape(citation)+'(?::|\\s)',txt,re.M): errors.append(str(rel)+': local reference without a definition '+citation)
    for i in identifiers(txt):
        if register is not None and i not in register: (errors if a.strict_register else warnings).append(str(rel)+': identifier absent from the register '+i)
        if pieces is not None and (selection is None or rel in selection) and i not in pieces: errors.append(str(rel)+': identifier absent from the writer evidence '+i)
if a.strict_register and not a.register: p.error('--strict-register requires --register')
if a.max_words is not None and a.max_words<1: p.error('--max-words must be positive')
if a.max_sheets is not None and a.max_sheets<1: p.error('--max-sheets must be positive')
if a.max_index_words<1: p.error('--max-index-words must be positive')
word_count=sum(len(t.split()) for r,t in texts.items() if r.suffix=='.md')
if a.max_words and word_count>a.max_words: errors.append('global word cap exceeded: '+str(word_count))
if a.max_sheets and len(sheets)>a.max_sheets: errors.append('sheet cap exceeded: '+str(len(sheets)))
if a.final:
    from coverage import verify as verify_coverage
    try: verify_coverage(campaign, source_raw)
    except (OSError, ValueError, KeyError, TypeError) as e: errors.append('Source coverage: '+str(e))
input=texts.get(pathlib.Path('INDEX.md'),'')
navigation=max(0,len(input.split())-words_author)
if not input.strip() or words_author>a.max_index_words: errors.append(diagnostics('INDEX.md',1,'cap',f'{words_author} words author, {navigation} generated navigation words, cap {a.max_index_words}','shorten author text before assembly'))
if dst.exists():
    for f in dst.rglob('*'):
        if f.is_symlink():
            errors.append('link in destination')
            continue
        if f.is_file() and (f.relative_to(dst) not in files or f.read_bytes()!=files[f.relative_to(dst)].read_bytes()): errors.append('different or stale destination: '+str(f.relative_to(dst)))
a.report.parent.mkdir(parents=True,exist_ok=True)
number=1
while True:
    trial=a.report.with_name('trial-'+a.report.stem+f'-{number:03d}'+a.report.suffix)
    if not trial.exists():break
    number+=1
with trial.open('x',encoding='utf-8') as f:
    f.write('# Assembly check\n\n'+str(len(files))+' files ; '+str(len(sheets))+' sheets ; '+str(word_count)+' words Markdown.\n\n')
    if sheets or a.queue:f.write('Sheets built by the orchestrator : '+str(sum(y.get('writing_origin')=='orchestrator' for _,y in sheets.values()))+' ; others sheets : '+str(sum(y.get('writing_origin')!='orchestrator' for _,y in sheets.values()))+'.\n\n')
    if a.queue:f.write(f'Index: {words_author} words author ; {navigation} generated navigation words; author cap {a.max_index_words}.\n\n')
    f.write('\n'.join('- ERROR : '+s for s in errors)+'\n')
    f.write('\n'.join('- Reserve: '+s for s in sorted(set(warnings)))+'\n')
    if register is None: f.write('\nRegister membership not checked.\n')
    if pieces is None: f.write('\nMembership in the writer evidence not checked.\n')
    elif selection is not None: f.write('\nEvidence membership limited to: '+', '.join(str(q) for q in sorted(selection))+'\n')
    f.write('\nCitation fidelity and visual rendering: separate check.\n\n')
    for rel,file in files.items(): f.write(str(rel)+' : '+hashlib.sha256(file.read_bytes()).hexdigest()+'\n')
if errors:
    print(len(errors),'errors ; no copy')
    print('Report of trial :',trial,file=sys.stderr)
    raise SystemExit(1)
if a.report.exists():
    print('REFUSED: final report already exists; choose a new name',file=sys.stderr)
    raise SystemExit(1)
shutil.copyfile(trial,a.report)
for dir in src.rglob('*'):
    if dir.is_dir() and not dir.is_symlink():(dst/dir.relative_to(src)).mkdir(parents=True,exist_ok=True)
for rel,f in files.items():
    d=dst/rel
    d.parent.mkdir(parents=True,exist_ok=True)
    if not d.exists(): shutil.copyfile(f,d)
print('Assembly conforms to the checks performed:',len(files),'files')
receipt=report.with_name(report.name+'.json')
if not receipt.exists():
    receipt.write_text(json.dumps(dict(compliant=True,final=a.final,sources=sources_raw,dirs=sorted(q.relative_to(source_raw).as_posix() for q in source_raw.rglob('*') if q.is_dir()),files={r.as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for r,f in files.items()}),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
