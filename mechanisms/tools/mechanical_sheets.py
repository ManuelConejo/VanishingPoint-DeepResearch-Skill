#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Checkable fragments for a writer without shell or network. mechanical_sheets.py prepare QUEUE.tsv GRID.tsv NEW_DIR; mechanical_sheets.py check BLOCKS.json REPLY_DIR. Produce copied fields and protected tables, not complete sheets. The writer inserts them verbatim into TEMPLATE-SHEET and writes around them. The orchestrator keeps the JSON manifest; no JSON collection required.'
import sys, argparse, json, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import read_queue, read_tsv, cell_markdown
from tally import type_status
START='# START MECHANICAL BLOCK'
END='# END MECHANICAL BLOCK'
def main():
    p=Parser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    q=sub.add_parser('prepare')
    q.add_argument('queue',type=Path)
    q.add_argument('grid',type=Path)
    q.add_argument('output',type=Path)
    q=sub.add_parser('check')
    q.add_argument('blocks',type=Path)
    q.add_argument('reply',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='check':
            blocks=json.loads(a.blocks.read_text())
            for name,expected in blocks.items():
                if Path(name).name!=name:raise ValueError('invalid sheet name')
                text=(a.reply/name).read_text()
                found_items=re.findall(re.escape(START)+'\\n(.*?)\\n'+re.escape(END),text,re.S)
                if found_items!=expected:raise ValueError('block modified, absent or moved: '+name)
            print('Mechanical blocks unchanged; also check the prose and package.')
            return 0
        file=read_queue(a.queue)
        grid=read_tsv(a.grid,['case_id','mech_id','status','excerpt_id','note'])
        if a.output.exists():raise ValueError('new folder required')
        blocks={}
        for r in file:
            if r['class'] in ('discarded','support contested'):continue
            m=r['mechanism']
            if not re.fullmatch('[A-Za-z0-9_-]+',m):raise ValueError('identifier unusable as a name')
            head='\n'.join(c+': '+json.dumps(r[source],ensure_ascii=False) for c,source in
                [('class_facts','class'),('hypothesis','hypothesis'),('seen_in','seen_in'),('what_to_measure','what_to_measure')])
            table=['| case_id | status | excerpt_id | note |','|---|---|---|---|']
            for g in grid:
                if g['mech_id']!=m:continue
                st=type_status(g) if 'kind' in g and 'read_by_program' in g else g['status']
                if st=='absent':continue
                table.append('| '+' | '.join(cell_markdown(v) for v in (g['case_id'],st,g['excerpt_id'],g['note']))+' |')
            blocks['E-'+m+'-01.md']=[head,'\n'.join(table)]
        a.output.mkdir(parents=True)
        for name,bs in blocks.items():
            (a.output/name).write_text('\n\n'.join(START+'\n'+b+'\n'+END for b in bs)+'\n')
        (a.output/'BLOCKS.json').write_text(json.dumps(blocks,ensure_ascii=False,indent=2)+'\n')
        print(len(blocks),'fragments prepared; complete the entire contract before assembly')
        return 0
    except (OSError,ValueError,KeyError,TypeError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
