#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Fold back checker citations after verification, without network. fold_back_additions.py GRID.tsv EXCERPTS.tsv SAMPLE.tsv OPINIONS.tsv NEW_DIR --repos repos --pages pages. additions: JSON list {path,lines,text[,source_id]}; [] or none if empty. Write GRID.tsv, EXCERPTS.tsv, EXCERPT-CHECK.json and ADDITIONS.json. Return 2 for listed refused additions, integrating only the others; return 1 for stale or invalid evidence, without output. Never change statuses.'
import sys, argparse, hashlib, json, subprocess, tempfile, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, options_table, options_git, positive, Path
from common_v4 import read_tsv, write_tsv, write_json, safe_path
from _archives41 import options_archive
from check_excerpts import Corpus, FIELDS, read_excerpts, check_passage, MAX_SOURCES, MAX_CORPUS_BYTES
from support_folder import check_context
from support import pairs
def main():
    p=Parser(description=__doc__)
    for name in ('grid','excerpts','sample','opinion','output'):p.add_argument(name,type=Path)
    p.add_argument('--repos',type=Path,required=True)
    p.add_argument('--pages',type=Path,required=True)
    options_table(p)
    options_git(p)
    options_archive(p)
    p.add_argument('--max-sources',type=positive,default=MAX_SOURCES)
    p.add_argument('--max-corpus-bytes',type=positive,default=MAX_CORPUS_BYTES)
    a=p.parse_args()
    try:
        output=safe_path(a.output)
        if output.exists():raise ValueError('destination new required')
        grid=read_tsv(a.grid,['case_id','mech_id','excerpt_id','status'])
        excerpts=read_excerpts(a.excerpts,a.max_bytes,a.max_lines)
        if any('_error' in x for x in excerpts):raise ValueError('malformed excerpts')
        draw_rows=read_tsv(a.sample,['mech_id','excerpt_id','context','case_ids'])
        opinion=read_tsv(a.opinion,['mech_id','excerpt_id','opinion','reason','additions'])
        if pairs(draw_rows)!=pairs(opinion):raise ValueError('opinions outside the draw or missing')
        sha=hashlib.sha256(a.grid.read_bytes()).hexdigest()
        if any(x.get('grid_sha256')!=sha for x in draw_rows):raise ValueError('grid differs from the sample: repeat the check')
        contexts={}
        for x in draw_rows:
            c=json.loads(x['context'])
            check_context(c,a.sample.parent)
            contexts[x['mech_id'],x['excerpt_id']]=(x,c)
        index, accepted, refused = {x['excerpt_id']: x for x in excerpts}, [], []
        with tempfile.TemporaryDirectory(prefix='additions-') as tmp:
            corpus=Corpus(a,tmp)
            for av in opinion:
                draw,c=contexts[av['mech_id'],av['excerpt_id']]
                text=av['additions'].strip()
                citations=[] if text in ('','none') else json.loads(text)
                if not isinstance(citations,list):raise ValueError('additions must be a JSON list')
                for citation in citations:
                    try:
                        if not isinstance(citation,dict):raise ValueError('unstructured citation')
                        source=citation.get('source_id',c['source_id'])
                        if source!=c['source_id']:raise ValueError('source unrelated to the pair')
                        row=dict(source_id=source,**{k:citation[k] for k in ('path','lines','text')})
                        if not check_passage(corpus.load(source),row):raise ValueError('text absent from the frozen range')
                        from support import case_ids
                        case=case_ids(draw)
                        linked=[x for x in grid if x['case_id'] in case and x['mech_id']==av['mech_id'] and x['excerpt_id']==av['excerpt_id']]
                        if not linked:raise ValueError('case pair absent from the tally')
                        existing=next((x for x in excerpts if all(x[k]==v for k,v in row.items())),None)
                        ident=existing['excerpt_id'] if existing else 'C-'+hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:20]
                        if ident in index and any(index[ident][k]!=v for k,v in row.items()):raise ValueError('collision of identifier')
                        if ident not in index:
                            row['excerpt_id']=ident
                            excerpts.append(row)
                            index[ident]=row
                        for x in linked:
                            ids=[i for i in x.get('associated_excerpts','').split(';') if i]
                            if ident!=x['excerpt_id'] and ident not in ids:ids.append(ident)
                            x['associated_excerpts']=';'.join(ids)
                        accepted.append(dict(mech_id=av['mech_id'],excerpt_id=av['excerpt_id'],addition=ident,**citation))
                    except (Refusal,ValueError,KeyError,TypeError) as e:
                        refused.append(dict(mech_id=av['mech_id'],excerpt_id=av['excerpt_id'],citation=citation,reason=str(e)))
            stage=Path(tmp)/'output'
            stage.mkdir()
            (stage/'EXCERPTS.tsv').write_text('\t'.join(FIELDS)+'\n'+''.join(
                '\t'.join(x[k].replace('\t',' ').replace('\r',' ').replace('\n',' ') for k in FIELDS)+'\n' for x in excerpts),encoding='utf-8')
            fields=list(grid[0])
            if 'associated_excerpts' not in fields:fields.append('associated_excerpts')
            write_tsv(stage/'GRID.tsv',fields,[dict(x,associated_excerpts=x.get('associated_excerpts','')) for x in grid])
            options=[]
            for name in ('repos','pages','max_bytes','max_lines','max_sources','max_corpus_bytes','max_archive_bytes','max_unpacked_bytes','max_member_bytes','max_members','max_repo_bytes'):
                options.extend(['--'+name.replace('_','-'),str(getattr(a,name))])
            cp=subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('check_excerpts.py')),str(stage/'EXCERPTS.tsv'),*options,str(stage/'EXCERPT-CHECK.json')],capture_output=True,text=True)
            if cp.returncode:raise ValueError(cp.stderr)
            write_json(stage/'ADDITIONS.json',dict(accepted=accepted,refused=refused,sha256_grid_before=sha,sha256_opinion=hashlib.sha256(a.opinion.read_bytes()).hexdigest()))
            import shutil
            output.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(stage,output)
        print(len(accepted),'additions accepted;',len(refused),'refused: see ADDITIONS.json')
        return 2 if refused else 0
    except (OSError,ValueError,KeyError,TypeError,Refusal) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
