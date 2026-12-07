#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Local assembler extensions (assemble.py --queue, --final, --steps). Internal module imported by assemble.py. REQUIRED_STEPS comes from STEPS.json and is also checked in SKILL.md. Package-relative paths: a non-empty product or skipped/<step>.md suffices. --steps JSON overrides this mapping. --queue: discarded and contested support classes have no sheet; preserve facts and reasons in DISCARDED.md or CONTESTED-SUPPORT.md. Other classes require a sheet.'
import sys, fnmatch, json, pathlib, re, tempfile
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser
from diagnostics import diagnostics
from common_v4 import safe_path, read_queue, read_json, ranked_list
REQUIRED_STEPS = {e['id']: [e['product']] for e in read_json(pathlib.Path(__file__).resolve().parents[1] / 'STEPS.json')}
DISCARDED = re.compile('(?:^| ; )retained=discard(?: ; |$)')
def check_steps(files, texts, configuration=None):
    steps = read_json(configuration) if configuration else REQUIRED_STEPS
    if not isinstance(steps, dict) or not steps:
        raise ValueError('empty or invalid step mapping')
    errors = []
    for step, patterns in steps.items():
        if not re.fullmatch('[\\w-]+', step) or not isinstance(patterns, list) or not patterns:
            raise ValueError('invalid step or patterns')
        if any(not isinstance(m, str) or not m or pathlib.PurePosixPath(m).is_absolute() or '..' in pathlib.PurePosixPath(m).parts for m in patterns):
            raise ValueError('reason of product outside package')
        note = texts.get(pathlib.Path('skipped') / (step + '.md'), '').strip()
        product = any(texts[r].strip() and any(fnmatch.fnmatchcase(r.as_posix(), m) for m in patterns) for r in files)
        if product and not configuration:
            from steps import check_product,catalogue
            e=next(x for x in catalogue() if x['id']==step)
            for rel in files:
                if any(fnmatch.fnmatchcase(rel.as_posix(),m) for m in patterns):
                    import tempfile
                    with tempfile.TemporaryDirectory() as d:
                        p=pathlib.Path(d)/rel
                        p.parent.mkdir(parents=True,exist_ok=True)
                        p.write_text(texts[rel])
                        try:check_product(d,dict(e,product=rel.as_posix()),json.loads(texts.get(pathlib.Path('COMPLETION-PARAMETERS.json'),'{}')).get('MAX_POINTER_SHARE',0.20))
                        except ValueError as ex:errors.append(str(ex))
        if not product and not note:
            errors.append('required step without a product or declaration: ' + step +
                           ' ; expected ' + ', '.join(patterns) + ' or skipped/' + step + '.md')
    errors.extend(check_declarations(texts))
    return errors
DECLARATION = re.compile('\\[DECL:([\\w-]+):(inconclusive|not done|inherited|reduced to[^\\]\\n]+)\\]')
STATE = re.compile('\\b(?:inconclusive|not done|inherited|reduced to|by declaration)\\b', re.I)
def check_declarations(texts):
    errors = []
    input = texts.get(pathlib.Path('INDEX.md'), '')
    sources = [(p,t) for p,t in texts.items() if p.name in ('HANDOVER.md','TRIAL.md') or p.parts[0] == 'skipped']
    for path, text in sources:
        markers = list(DECLARATION.finditer(text))
        for number,line in enumerate(text.splitlines(),1):
            for word in STATE.finditer(re.sub('«[^»]*»|“[^”]*”|"[^"]*"',lambda m:' '*len(m[0]),DECLARATION.sub(lambda m:' '*len(m[0]),line))):
                errors.append(diagnostics(path,number,word[0],'declaration without a marker','write matching [DECL:step:status] in INDEX.md and skipped/step.md; rephrase a general rule'))
        for m in markers:
            marker, step = m[0], m[1]
            if step not in REQUIRED_STEPS and step not in {e['comparison']['id'] for e in read_json(pathlib.Path(__file__).resolve().parents[1]/'STEPS.json') if 'comparison' in e}:
                errors.append('unknown declaration step: ' + step)
            if marker not in input:
                errors.append('declaration absent from INDEX.md: ' + marker)
            note = texts.get(pathlib.Path('skipped')/(step+'.md'), '')
            if marker not in note:
                errors.append('declaration absent from skipped/' + step + '.md : ' + marker)
    return errors
def no_recipe(y,text):
    if y.get('writing_origin')!='orchestrator':return False
    m=re.search("^## This than[’']on done\\s*\\n(.*?)(?=^## |\\Z)",text,re.M|re.S)
    if not m:return True
    action=m[1].strip()
    return not action or bool(re.search('not extracted here|see (?:the )?sources|refer to|reference',action,re.I))
def writing_summary(sheets):
    n=sum(y.get('writing_origin')=='orchestrator' for _,y in sheets.values())
    others=len(sheets)-n
    return f'Sheets built by the orchestrator : {n} ; others sheets : {others}.\n\n'
def add_to_queue(path, files, texts, sheets, require_sheets=False):
    if not texts.get(pathlib.Path('INDEX.md'), '').strip():
        raise ValueError('INDEX.md absent or empty before adding the classification')
    lines = read_queue(path)
    order, discarded = [], []
    for line in lines:
        ident = line['mechanism']
        if line['class'] in ('discarded','support contested'):
            if any(y.get('mechanism') in (ident,'MECHANISM-'+ident) for _,y in sheets.values()) or any(r.stem in (ident,'MECHANISM-'+ident) and r.suffix=='.md' for r in files):
                raise ValueError('sheet forbidden for '+line['class']+' : '+ident)
            discarded.append((ident,line['class']))
            continue
        if require_sheets and not any(y.get('mechanism') in (ident, 'MECHANISM-' + ident) for _, y in sheets.values()):
            raise ValueError('checked sheet absent for the classified mechanism: ' + ident)
        mappings = [r for r in files if r.suffix == '.md' and r.parent == pathlib.Path('sheets') and
                           (r.stem in (ident, 'MECHANISM-' + ident) or any(fr == r and y.get('mechanism') in (ident, 'MECHANISM-' + ident)
                                for fr, y in sheets.values()))]
        if not mappings:
            raise ValueError('sheet absent for the classified mechanism: ' + ident)
        for r in sorted(mappings):
            if r in order:
                raise ValueError('sheet attached to several mechanisms: ' + str(r))
            order.append(r)
    if discarded:
        absent = [i for i,class_ in discarded if not re.search('(?<![\\w-])' + re.escape(i) + '(?![\\w-])', texts.get(pathlib.Path('CONTESTED-SUPPORT.md' if class_=='support contested' else 'DISCARDED.md'),''))]
        if absent:
            raise ValueError('discarded without a reason in DISCARDED.md or CONTESTED-SUPPORT.md: ' + ', '.join(absent))
    if any(r.parent == pathlib.Path('sheets') and r.suffix == '.md' and r not in order for r in files):
        raise ValueError('sheet absent from the classified queue')
    contents='# List by class of facts\n\n| class | mechanism | name |\n|---|---|---|\n'+''.join('| '+r['class']+' | '+r['mechanism']+' | '+r['name'].replace('|','&#124;')+' |\n' for r in lines)
    without=[r for r in order if any(fr==r and no_recipe(y,texts[r] if r in texts else files[r].read_text()) for fr,y in sheets.values())]
    if without:
        input=texts[pathlib.Path('INDEX.md')]
        start=re.search('^## .*to borrow first|^## .*to borrow first',input,re.M|re.I)
        if start and any(r.stem in input[start.start():].split('\n## ',1)[0] for r in without):raise ValueError('sheet without a recipe among the items to borrow first')
    navigation = (contents + '\n[Complete list by class](LIST-BY-CLASS.md)\n\n' +
                  '\n'.join('- [' + r.stem + '](' + r.as_posix() + ')' for r in order if r not in without) + ('\n\n## Sheets built by program, without an extracted recipe\n\n'+'\n'.join('- ['+r.stem+']('+r.as_posix()+')' for r in without) if without else '') + '\n\n')
    additions = {pathlib.Path('LIST-BY-CLASS.md'): ranked_list(lines), pathlib.Path('QUEUE.tsv'): safe_path(path).read_text(encoding='utf-8'),
              pathlib.Path('INDEX.md'): texts.get(pathlib.Path('INDEX.md'), '').rstrip() + '\n\n' + writing_summary(sheets) + navigation}
    for rel in (pathlib.Path('LIST-BY-CLASS.md'), pathlib.Path('QUEUE.tsv')):
        if rel in texts and texts[rel] != additions[rel]:
            raise ValueError('existing classified file differs: ' + str(rel))
    work = pathlib.Path(tempfile.mkdtemp(prefix='assembly-v4-'))
    for rel, text in additions.items():
        q = work / rel
        if rel == pathlib.Path('QUEUE.tsv'):
            q.write_bytes(safe_path(path).read_bytes())
        else:
            q.write_text(text, encoding='utf-8')
        files[rel], texts[rel] = q, text
    priority = [pathlib.Path('LIST-BY-CLASS.md'), pathlib.Path('INDEX.md'), *order]
    ordered_files = {r: files[r] for r in priority}
    ordered_files.update((r, f) for r, f in files.items() if r not in ordered_files)
    files.clear()
    files.update(ordered_files)
def no_code(text):
    lines, closure = [], None
    for line in text.splitlines(keepends=True):
        m = re.match('^ {0,3}(`{3,}|~{3,})', line)
        if closure:
            if m and m[1][0] == closure[0] and len(m[1]) >= len(closure):
                closure = None
            lines.append('\n')
        elif m:
            closure = m[1]
            lines.append('\n')
        elif line.startswith('    ') or line.startswith('\t'):
            lines.append('\n')
        else:
            lines.append(line)
    return re.sub('(`+)(.*?)\\1', '', ''.join(lines), flags=re.S)
def yaml_of_template(text):
    'Strict template reader: flat object, strings and string lists. Always used; no external module, constructor, alias or YAML object. Accept single/double quoted strings, comments and block lists. Multiline styles and nested objects require explicit conversion.'
    def scalar(s):
        s = s.strip()
        if s.startswith('"'):
            decoder = json.JSONDecoder()
            value, end = decoder.raw_decode(s)
            if s[end:].strip() and not s[end:].lstrip().startswith('#'):
                raise ValueError('invalid YAML string continuation')
            return value
        if s.startswith("'"):
            m = re.fullmatch("'((?:[^']|'')*)'\\s*(?:#.*)?", s)
            if not m:
                raise ValueError('invalid simple YAML string')
            return m[1].replace("''", "'")
        s = re.split('\\s+#', s, maxsplit=1)[0].strip()
        if not s or s == 'null' or s == '~':
            return None
        if s in ('true', 'false'):
            return s == 'true'
        if re.fullmatch('[-+]?\\d+(?:\\.\\d+)?', s):
            return float(s) if '.' in s else int(s)
        if s[0] in '|>&*!{[' or ': ' in s:
            raise ValueError('YAML outside the template subset; use strings and lists')
        return s
    object, current = {}, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = re.fullmatch('\\s*-\\s+(.+)', line)
        if m:
            if current is None or not isinstance(object[current], list):
                raise ValueError('YAML list without a field')
            object[current].append(scalar(m[1]))
            continue
        m = re.fullmatch('([\\w]+):(?:\\s+(.*))?', line)
        if not m or m[1] in object:
            raise ValueError('invalid or duplicate YAML field')
        current, s = m[1], (m[2] or '').strip()
        if not s or s.startswith('#'):
            object[current] = []
        elif s.startswith('['):
            m = re.fullmatch('\\[(.*)\\]\\s*(?:#.*)?', s)
            if not m:
                raise ValueError('invalid YAML list')
            chunks = re.split(',(?=(?:[^"\']|"[^"]*"|\'(?:[^\']|\'\')*\')*$)', m[1])
            object[current] = [scalar(v) for v in chunks] if m[1].strip() else []
        else:
            object[current] = scalar(s)
    return object
if __name__ == '__main__':
    Parser(description=__doc__).parse_args()
