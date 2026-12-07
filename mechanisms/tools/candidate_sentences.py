#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'List sentences to reread without concluding they are false. candidate_sentences.py FILE_OR_DIR... --out SENTENCES.tsv. Detect effect/absolute verbs and numbers with units (%, points, etc.). Reviewers compare the measure and its unit with the source; a citation alone proves no effect. Ignore code blocks and inline code; standard library only.'
import sys, argparse, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from assembly_v4 import no_code
from common_v4 import safe_path, write_tsv
EFFECT=re.compile('\\b(?:reduc\\w*|reduc\\w*|reduce|avoid\\w*|avoid|guarantee\\w*|remov\\w*|disappear\\w*|disappear\\w*|prevent\\w*|never|always)\\b',re.I)
UNIT=re.compile('\\b\\d+(?:[.,]\\d+)?\\s*(?:%|per\\s+cent|points?\\b|ms\\b|s\\b|seconds?\\b|minutes?\\b|hours?\\b|times\\b|bytes?\\b|euros?\\b)',re.I)
def candidates(text):
    text=re.sub('\\[DECL:[^\\]\\n]+\\]',lambda m:' '*len(m[0]),text)
    text=re.sub('(?:<!-- MECHANICAL-BLOCK:start -->.*?<!-- MECHANICAL-BLOCK:end -->|# START MECHANICAL BLOCK.*?# END MECHANICAL BLOCK)',lambda m:'\n'*m[0].count('\n'),text,flags=re.S)
    text=no_code(text)
    for n,line in enumerate(text.splitlines(),1):
        for phrase in re.split('(?<=[.!?])\\s+(?=[A-ZÀ-Ü])',line):
            phrase=phrase.strip()
            for reason,regex in (('effect without measure, to check',EFFECT),('number-unit',UNIT)):
                if regex.search(phrase):yield n,reason,phrase
def unmeasured_effects(text,measures=()):
    errors=[]
    for n,reason,phrase in candidates(text):
        if reason!='effect without measure, to check':continue
        proven=any('[measure:'+r['excerpt_id']+']' in phrase and
            re.search('(?<![\\d.,])'+re.escape(r['value'])+'\\s*'+re.escape(r['unit'])+'(?!\\w)',phrase) for r in measures)
        if not proven:errors.append('line '+str(n)+' : effect without measure cited and confirmed: '+phrase)
    return errors
def measures_of_file(p,text,measures):
    m, ident = re.match('\\A---\\r?\\n(.*?)\\r?\\n---', text, re.S), ''
    if m:
        from assembly_v4 import yaml_of_template
        ident=yaml_of_template(m[1]).get('mechanism','').removeprefix('MECHANISM-')
    elif p.stem.startswith('MECHANISM-'):ident=p.stem.removeprefix('MECHANISM-')
    return [r for r in measures if r['mech_id']==ident] if ident else measures
def main():
    p=Parser(description=__doc__)
    p.add_argument('inputs',nargs='+',type=Path)
    p.add_argument('--out', dest='output',type=Path,required=True)
    p.add_argument('--blocking',action='store_true')
    p.add_argument('--evidence-dir',type=Path)
    a=p.parse_args()
    try:
        files=set()
        for input in a.inputs:
            input=safe_path(input)
            if not input.exists():raise ValueError('input absent')
            files.update(input.rglob('*.md') if input.is_dir() else [input])
        if safe_path(a.output) in files:raise ValueError('output coincides with input')
        lines=[dict(file=str(f),line=n,reason=m,phrase=t) for f in sorted(files) for n,m,t in candidates(safe_path(f).read_text(encoding='utf-8'))]
        write_tsv(a.output,['file','line','reason','phrase'],lines)
        errors, measures = [], []
        if a.blocking:
            if a.evidence_dir:
                from fact_classes import data,table
                _,_,_,bad,_,ok=data(a.evidence_dir)
                measures=[r for r in table(a.evidence_dir/'MEASURES.tsv',['mech_id']) if r['mech_id'] in ok-bad]
            for f in files:
                t=f.read_text(encoding='utf-8')
                errors.extend(str(f)+' : '+e for e in unmeasured_effects(t,measures_of_file(f,t,measures)))
        print(len(lines),'candidate sentences; human verification required')
        for e in errors:print(e,file=sys.stderr)
        return int(bool(errors))
    except (OSError,ValueError) as e:
        print('REFUSED :',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
