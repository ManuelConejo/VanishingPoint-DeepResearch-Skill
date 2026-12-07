#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: header.py COMMON.md SPECIALISED.md PARAMETERS.json PROMPT.txt. Inputs: TEMPLATE-MISSION, specialised template, JSON {PARAMETER_NAME: text}. Output: common section 1 TO SEND plus complete specialised TO SEND block, without duplicating the final contract. Refuse unfilled parameters and an existing output file. --role extraction|writing|usage|fidelity selects exactly one pilot block <!-- ROLE:name --> ... <!-- END-ROLE --> before substitution. First select only useful role/product blocks in a specialised copy (pilot, trial, synthesis/guide); no implicit selection. No prefilled path or topic. Reread, then apply name and access checks.'
import sys, argparse, json, pathlib, re
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from brief import block as extract_block
p=Parser(description=__doc__)
for n in ('common','specialised','parameters','output'): p.add_argument(n,type=pathlib.Path)
p.add_argument('--role',choices=['extraction','writing','usage','fidelity','reader','decoy','judge'])
p.add_argument('--block',help='format identifier in ROLES.md')
a=p.parse_args()
def block(f):
    return extract_block(f.read_text(encoding='utf-8'),a.block if f==a.specialised else None)
common=block(a.common).split('\n\n',1)[0]
specialised=block(a.specialised)
markers=re.findall('<!-- ROLE:([a-z]+) -->\\n([\\s\\S]*?)<!-- END-ROLE -->',specialised)
if markers:
    if not a.role: p.error('--role required for this template')
    if [r for r,_ in markers].count(a.role)!=1: p.error('role absent or duplicate')
    specialised=re.sub('<!-- ROLE:([a-z]+) -->\\n([\\s\\S]*?)<!-- END-ROLE -->', lambda m:m[2].strip() if m[1]==a.role else '',specialised)
elif a.role: p.error('template without role blocks')
params=json.loads(a.parameters.read_text(encoding='utf-8'))
if not isinstance(params,dict) or not all(isinstance(v,str) for v in params.values()): p.error('text object required')
t=common+'\n\n'+specialised+'\n'
t=re.sub('@([A-Z0-9_]+)@',lambda m:params.get(m[1],m[0]),t)
missing=sorted(set(re.findall('@[A-Z0-9_]+@',t)))
if missing: p.error('unfilled parameters: '+', '.join(missing))
with a.output.open('x',encoding='utf-8') as f: f.write(t)
