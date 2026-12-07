#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Extract the single TO SEND block; bound words BEFORE writing. brief.py TEMPLATE.md OUTPUT.txt --common TEXT --max-words N. Fill @...@ parameters in a copy, then recheck it with --check; never submit a brief with an empty parameter. brief.py PROMPT.txt --check --max-words N.'
import sys, argparse, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
def select(text, ident):
    if ident is None:return text
    m=re.search('<!-- FORMAT:'+re.escape(ident.upper())+' -->\\n([\\s\\S]*?)<!-- END-FORMAT -->',text)
    if not m:raise ValueError('role block absent: '+ident)
    return m[1]
def block(text, ident=None):
    text=select(text,ident)
    titles=list(re.finditer('^## .*$',text,re.M))
    selected=[(i,m) for i,m in enumerate(titles) if re.search('to send',m[0],re.I)]
    if len(selected)!=1:raise ValueError('exactly one TO SEND heading required')
    i,m=selected[0]
    return text[m.end():].split('<!-- END-SEND -->',1)[0].strip()
def main():
    p=Parser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path,nargs='?')
    p.add_argument('--common',default='')
    p.add_argument('--max-words',type=int,required=True)
    p.add_argument('--check',action='store_true')
    p.add_argument('--block',help='format identifier in ROLES.md')
    a=p.parse_args()
    try:
        text=select(a.input.read_text(),a.block)
        text=text if a.check else a.common.strip()+'\n\n'+block(text)+'\n'
        n=len(text.split())
        if a.max_words<1 or n>a.max_words:raise ValueError(f'{n} words > cap {a.max_words} ; shorten the context or attach details as evidence')
        if a.check:
            if re.search('@[A-Z][A-Z0-9_]*@',text):raise ValueError('unfilled parameters')
        else:
            if not a.output:raise ValueError('output required')
            with a.output.open('x') as f:f.write(text)
        print(str(n)+' words ; cap '+str(a.max_words))
        return 0
    except (OSError,ValueError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
