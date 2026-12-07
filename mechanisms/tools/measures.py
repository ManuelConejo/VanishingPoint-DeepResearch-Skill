#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Import numbers from confirmed passages with comparison conditions. measures.py PAPER-PASSAGES.json ANNOTATIONS.tsv MEASURES.tsv. Passages produced by check_readings.py; no network rereading. Without a mechanism, mech_id stays empty. Unspecified comparator and unknown budget remain explicit.'
import sys, argparse, json, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import read_tsv, write_tsv
FIELDS=['mech_id','value','unit','task','comparator','equal_budget','source_read','confirmed_passage','excerpt_id']
FIGURE=re.compile('(?<![\\w.,])[-+−]?\\d+(?:[.,]\\d+)?(?![\\w.,])')
def numbers(t):return [m[0].replace('−','-') for m in FIGURE.finditer(t)]
def number_unit_present(value,unit,text):
    text=text.replace('−','-')
    value=value.replace('−','-')
    if unit=='no unit':return value in numbers(text)
    reason='(?<![\\d.,])'+re.escape(value)+'(?:\\s*/\\s*[-+]?\\d+(?:[.,]\\d+)?)*\\s*'+re.escape(unit)+'(?!\\w)'
    return bool(re.search(reason,text))
def check_coverage(passages,measures):
    for p in passages:
        for value in numbers(p['passage']):
            if not any(x['excerpt_id']==p['excerpt_id'] and x['value'].lstrip('+')==value.lstrip('+') for x in measures):
                raise ValueError('measure missing for '+p['excerpt_id']+' : '+value)
def import_data(passages,annotations):
    ps=json.loads(Path(passages).read_text())['confirmed_passages']
    idx={p['excerpt_id']:p for p in ps}
    rows=read_tsv(annotations,['excerpt_id','mech_id','value','unit','task','comparator','equal_budget'])
    result, seen = [], set()
    for n,x in enumerate(rows,2):
        x['value']=x['value'].replace('−','-')
        p=idx.get(x['excerpt_id'])
        key=(x['excerpt_id'],x['value'],x['unit'])
        if key in seen:raise ValueError('duplicate measure: line '+str(n))
        seen.add(key)
        for k in ('task','comparator','unit'):
            if not x[k].strip():raise ValueError(k+' required: line '+str(n))
        if x['equal_budget'] not in ('yes','no','unknown'):raise ValueError('equal_budget: yes/no/unknown required')
        if not p or x['value'] not in numbers(p['passage']):raise ValueError('measure outside a confirmed passage: line '+str(n))
        if not number_unit_present(x['value'],x['unit'],p['passage']):raise ValueError('unit absent from the passage: line '+str(n))
        result.append(dict(x,source_read=p['url'],confirmed_passage='yes'))
    check_coverage(ps,result)
    return result
if __name__=='__main__':
    p=Parser(description=__doc__)
    for n in ('passages','annotations','output'):p.add_argument(n,type=Path)
    a=p.parse_args()
    try:
        write_tsv(a.output,FIELDS,import_data(a.passages,a.annotations))
        print('Measures imported and coverage checked')
    except (OSError,ValueError,KeyError) as e:p.exit(1,'REFUSED : '+str(e)+'\n')
