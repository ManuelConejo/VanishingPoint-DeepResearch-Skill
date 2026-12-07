#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'STEPS.json: single source of steps and products used by the assembler. steps.py --check validates the twelve steps and their references.'
import sys, argparse, json, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
MAX_POINTER_SHARE = 0.20
POINTER = re.compile('not extracted here|to extract|see (?:the )?(?:sources|notes|tallies)|reference only',re.I)
def catalogue():
    return json.loads((Path(__file__).resolve().parents[1]/'STEPS.json').read_text())
def check_product(root,step,max_pointer_share=None):
    import csv
    if max_pointer_share is None:
        param=Path(root)/'COMPLETION-PARAMETERS.json'
        max_pointer_share=json.loads(param.read_text()).get('MAX_POINTER_SHARE',MAX_POINTER_SHARE) if param.exists() else MAX_POINTER_SHARE
    if not 0<=max_pointer_share<=1:raise ValueError('MAX_REFERENCE_SHARE must be between 0 and 1')
    products=sorted(Path(root).glob(step['product']))
    if not products:raise ValueError('product absent : '+step['id']+' / '+step['product'])
    for p in products:
        text=p.read_text(encoding='utf-8')
        if not text.strip():raise ValueError('product empty : '+str(p))
        if p.suffix=='.tsv':
            with p.open(encoding='utf-8',newline='') as f:
                rows=list(csv.reader(f,delimiter='\t',quoting=csv.QUOTE_NONE))
            if len(rows)<2 or not any(any(v.strip() for v in x) for x in rows[1:]):raise ValueError('product without data: '+str(p))
            if any(len(x)!=len(rows[0]) for x in rows[1:]):raise ValueError('invalid TSV product width: '+str(p))
            useful=[' '.join(x) for x in rows[1:]]
        else:useful=[x for x in text.splitlines() if x.strip() and not x.startswith('#')]
        if not useful:raise ValueError('product without content: '+str(p))
        part=sum(bool(POINTER.search(x)) for x in useful)/len(useful)
        if part>max_pointer_share:raise ValueError(f'product has hollow references: {p} ; part={part:.3f} > MAX_POINTER_SHARE={max_pointer_share}')
def check_end_step(root,ident,max_pointer_share=None):
    es=catalogue()
    ids=[e['id'] for e in es]
    if ident not in ids:raise ValueError('unknown step: '+ident)
    i=ids.index(ident)
    if i>=4:
        from exclusion_triage import check_campaign
        check_campaign(root)
    for e in es[max(0,i-1):i+1]:
        if e.get('optional') and not list(Path(root).glob(e['product'])):continue
        check_product(root,e,max_pointer_share)
def main():
    p=Parser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true')
    a=p.parse_args()
    r=Path(__file__).resolve().parents[1]
    es, errors = catalogue(), []
    if len(es)!=12 or len({e['id'] for e in es})!=12:errors.append('twelve distinct steps required')
    for e in es:
        if '**'+e['product']+'**' not in e['walk']:errors.append(e['id']+' : product absent from the workflow')
        for ref in e['references'].split(', '):
            file, _, anchor = ref.partition('#')
            target = r / file
            if not target.is_file():
                errors.append('reference absent: '+ref)
            elif anchor:
                titles = re.findall('^#+ (.+)$', target.read_text(), re.M)
                anchors = {re.sub('[^\\w -]', '', x.lower()).replace(' ', '-') for x in titles}
                if anchor not in anchors:
                    errors.append('anchor absent : '+ref)
    if 'STEPS.json' not in (r/'SKILL.md').read_text():errors.append('step source not cited')
    print('\n'.join(errors) if errors else 'Steps and products consistent : '+str(len(es)))
    return int(bool(errors))
if __name__=='__main__':raise SystemExit(main())
