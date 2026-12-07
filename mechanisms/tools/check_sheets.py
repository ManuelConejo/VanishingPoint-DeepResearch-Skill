#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Check "Seen in" tables against GRID.tsv, without judging their substance. check_sheets.py SHEET_DIR GRID.tsv REPORT.json. Table columns: case_id | status | excerpt_id | note. The mechanism comes from the YAML mechanism field; notes compared with whitespace normalised.'
import sys, argparse, csv, json, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, Path
from common_v4 import safe_path, read_cell_markdown
from assembly_v4 import yaml_of_template
from tally import type_status
def normalise(t):return ' '.join(t.split())
def check_table(text, mechanism, grid):
    section=re.search('^## (?:Seen in|Backing by case)[^\\n]*\\n(.*?)(?=^## |\\Z)',text,re.M|re.S)
    if not section:return ['table Seen in absent']
    counts = []
    for r in grid:
        if r['mech_id'] != mechanism:
            continue
        line = dict(r)
        if 'kind' in line or 'read_by_program' in line:
            try:
                line['status'] = type_status(line)
            except (Refusal, ValueError, KeyError) as e:
                return ['invalid evidence kind: ' + str(e)]
        counts.append(line)
    expected={r['case_id']:r for r in counts if r['status'] in ('present','prescribed','partial','contrary')}
    errors, seen, columns = [], set(), None
    for line in section[1].splitlines():
        if not line.strip().startswith('|'):continue
        cells=[read_cell_markdown(v.strip()) for v in re.split('(?<!\\\\)\\|',line.strip())[1:-1]]
        if 'case_id' in cells:
            columns=cells
            continue
        if not columns or all(re.fullmatch('[: -]+',c) for c in cells):continue
        if len(cells)!=len(columns):
            errors.append('incorrect table width')
            continue
        r=dict(zip(columns,cells))
        case=r.get('case_id','')
        if case in seen or case not in expected:
            errors.append('case absent from the grid or repeated: '+case)
            continue
        seen.add(case)
        for k in ('status','excerpt_id','note'):
            if k not in r or normalise(r[k]) != normalise(expected[case].get(k,'')):
                errors.append(case+' : '+k+' differs from GRID.tsv')
    if seen!=set(expected):errors.append('cases missing from Seen in: '+', '.join(sorted(set(expected)-seen)))
    if expected and columns is None:errors.append('table header absent')
    return errors
def check(dir,grid):
    with safe_path(grid).open(encoding='utf-8',newline='') as f:
        reader=csv.DictReader(f,delimiter='\t')
        if not {'case_id','mech_id','status','excerpt_id','note'} <= set(reader.fieldnames or []):raise ValueError('columns of grid required, including note')
        lines=list(reader)
    errors=[]
    for p in sorted(safe_path(dir).glob('E-*.md')):
        text=safe_path(p).read_text()
        m=re.match('\\A---\\r?\\n(.*?)\\r?\\n---',text,re.S)
        if not m:
            errors.append(p.name+' : YAML absent')
            continue
        y=yaml_of_template(m[1])
        mech=y.get('mechanism','').removeprefix('MECHANISM-')
        if mech.startswith('T') and not any(r['mech_id']==mech for r in lines):continue
        errors.extend(p.name+' : '+e for e in check_table(text,mech,lines))
    return errors
def main():
    p=Parser(description=__doc__)
    p.add_argument('sheets',type=Path)
    p.add_argument('grid',type=Path)
    p.add_argument('report',type=Path)
    a=p.parse_args()
    try:
        errors=check(a.sheets,a.grid)
        with safe_path(a.report).open('x') as f:json.dump(dict(valid=not errors,errors=errors),f,ensure_ascii=False,indent=2)
        print(len(errors),'Seen in gaps')
        return int(bool(errors))
    except (OSError,ValueError,TypeError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
