#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I check_excerpts.py EXCERPTS.tsv --repos REPOS_DIR --pages PAGES_DIR OUTPUT.json. Columns: excerpt_id, source_id, path, lines (inclusive N or N-M), text. source_id: frozen repo folder or page key. For a page, path=text.txt; receipt.json contains url and text_sha256. Check SHA256 before reading. Normalise whitespace runs; retain case sensitivity. Decoy: another randomly drawn source per excerpt; search full files, record counts and source in the report. No automatic statistical threshold by default. --decoy-threshold RATE requires a strictly lower rate (default 1.01, informative decoy). Raw TSV fields, without CSV quoting. rc=1 if evidence, excerpt or threshold cannot be verified.'
import sys, argparse, hashlib, json, math, random, re, tempfile, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Repo, SafeGit, Refusal, key, distinct_destination, write_json, git_lines, read_json, read_bounded_bytes, options_git, options_table, positive, relative, no_links, text_blob, Path
from _archives41 import is_archive, open_archive, options_archive
from diagnostics import diagnostics
SEED, DECOY_THRESHOLD, MAX_SOURCES = 0, 1.01, 1000
MAX_CORPUS_BYTES = 2 * 1024 * 1024 * 1024
CORPUS_CAP_MESSAGE = 'read corpus exceeds --max-corpus-bytes; increase this bound in the check budget or reduce the corpus'
def repair_source(error):
    return ('adjust --max-corpus-bytes then recheck' if '--max-corpus-bytes' in str(error)
            else 'restore the frozen source and its receipt, correct the range then recheck')
RANGE, FIELDS = re.compile('([1-9][0-9]*)(?:-([1-9][0-9]*))?'), ('excerpt_id', 'source_id', 'path', 'lines', 'text')
def normalise(text):
    return ' '.join(text.split())
def check_passage(files, line):
    'The same verbatim check (normalised whitespace) applies to every excerpt.'
    path = relative(line['path'])
    line_range = RANGE.fullmatch(line['lines'])
    if line_range is None:
        raise Refusal('invalid_lines', 'invalid line numbers')
    if path not in files:
        raise Refusal('missing_path', 'text file absent from the source')
    content = git_lines(files[path])
    start, end = int(line_range[1]), int(line_range[2] or line_range[1])
    if start > end or end > len(content):
        raise Refusal('invalid_lines', 'lines outside the file')
    text = normalise(line['text'])
    if not text:raise Refusal('empty_excerpt', 'text of excerpt empty')
    return text in normalise('\n'.join(content[start-1:end]))
class Corpus:
    def __init__(self, a, home):
        self.a = a
        self.git = None
        self.home = home
        self.refusal = {}
        self.sources = {}
        self.cache = {}
        self.raw = {}
        self.versions = {}
        self.total = 0
        self.evidence = {}
        for kind, root in (('repo', a.repos), ('page', a.pages)):
            root = no_links(root)
            if not root.is_dir():
                raise Refusal('invalid_source', 'dir of sources absent')
            for dir in sorted(root.iterdir()):
                if not dir.is_dir() or not (dir/'receipt.json').exists():
                    continue
                no_links(dir)
                key(dir.name)
                if dir.name in self.sources:
                    raise Refusal('ambiguous_source', 'identifier shared by a page and a repo')
                self.sources[dir.name] = (kind, dir)
                if len(self.sources) > a.max_sources:
                    raise Refusal('too_big', 'too many sources in the corpus')
    def note_refused(self, identifier):
        kind, dir = self.sources[identifier]
        if kind != 'page': return False
        receipt = read_json(dir/'receipt.json', self.a.max_bytes)
        return isinstance(receipt, dict) and receipt.get('origin') == 'agent_note'
    def load(self, identifier):
        key(identifier)
        if identifier in self.refusal:raise self.refusal[identifier]
        if identifier in self.cache:
            return self.cache[identifier]
        if identifier not in self.sources:
            raise Refusal('missing_source', 'source_id absent from the corpus')
        kind, dir = self.sources[identifier]
        files = {}
        def evidence(p):
            self.evidence[str(p.absolute())] = hashlib.sha256(p.read_bytes()).hexdigest()
        evidence(dir/'receipt.json')
        if kind == 'page':
            receipt = read_json(dir/'receipt.json', self.a.max_bytes)
            if (not isinstance(receipt, dict) or receipt.get('origin') == 'agent_note' or not isinstance(receipt.get('url'), str) or not receipt['url'] or
                    not isinstance(receipt.get('text_sha256'), str)):
                raise Refusal('invalid_receipt', 'page receipt without URL or hash')
            data = read_bounded_bytes(dir/'text.txt', self.a.max_bytes)
            if hashlib.sha256(data).hexdigest() != receipt['text_sha256']:
                raise Refusal('invalid_hash', 'page text differs from its receipt')
            evidence(dir/'text.txt')
            files['text.txt'] = data.decode('utf-8')
            self.total += len(data)
        else:
            if is_archive(dir):
                repo = open_archive(dir, self.a)
                evidence(dir/'archive.tar.gz')
            else:
                if self.git is None: self.git = SafeGit(self.a, self.home)
                repo = Repo(dir, self.git)
                for q in sorted(dir.rglob('*')):
                    if q.is_file() and not q.is_symlink():evidence(q)
            self.versions[identifier] = repo.version if is_archive(dir) else repo.receipt['version']
            self.raw[identifier] = {}
            repo.load_blobs(f['path'] for f in repo.files if f['type'] == 'blob' and f['mode'] != '120000')
            for f in repo.files:
                if f['type'] != 'blob' or f['mode'] == '120000':
                    continue
                data = repo.blob(f['path'])
                self.raw[identifier][f['path']] = data
                self.total += len(data)
                if self.total > self.a.max_corpus_bytes:
                    self.refusal[identifier]=Refusal('too_big', CORPUS_CAP_MESSAGE)
                    raise self.refusal[identifier]
                if b'\x00' not in data:
                    files[f['path']] = text_blob(data)[0]
        if self.total > self.a.max_corpus_bytes:
            raise Refusal('too_big', CORPUS_CAP_MESSAGE)
        self.cache[identifier] = files
        return files
def read_excerpts(path, maximum, max_lines, fields=FIELDS):
    lines = read_bounded_bytes(path, maximum).decode('utf-8-sig').split('\n')
    if lines[-1] == '': lines.pop()
    if not lines:
        raise Refusal('invalid_schema', 'TSV header absent')
    names = lines[0].removesuffix('\r').split('\t')
    if len(set(names)) != len(names) or not set(fields) <= set(names):
        raise Refusal('invalid_schema', 'missing or duplicate TSV columns')
    if len(lines)-1 > max_lines:
        raise Refusal('too_big', 'too of lines TSV')
    result, identifiers = [], set()
    for number, text in enumerate(lines[1:], 2):
        values = text.removesuffix('\r').split('\t')
        line = dict(zip(names, values))
        line['_line'] = number
        if len(values) != len(names):
            line['_error'] = 'width_incorrect'
            line.setdefault('excerpt_id', '')
        else:
            identifier = line['excerpt_id']
            if not identifier.strip() or identifier in identifiers:
                raise Refusal('invalid_identifier', f'empty or duplicate excerpt_id, line {number}')
            identifiers.add(identifier)
        result.append(line)
    return result
def read_jsonl_excerpts(p,maximum,max_lines):
    lines=read_bounded_bytes(p,maximum).decode('utf-8-sig').splitlines()
    if len(lines)>max_lines:raise Refusal('too_big','too of lines JSONL')
    rows, ids = [], set()
    for n,text in enumerate(lines,1):
        x=json.loads(text)
        if not isinstance(x,dict) or set(x)!=set(FIELDS) or any(not isinstance(x[k],str) for k in FIELDS):
            raise Refusal('invalid_schema',f'JSONL line {n} : five text fields required')
        if not x['excerpt_id'] or x['excerpt_id'] in ids:raise Refusal('invalid_identifier',f'JSONL line {n} : empty or duplicate identifier')
        ids.add(x['excerpt_id'])
        x={k:(' '.join(v.split()) if k=='text' else v) for k,v in x.items()}
        if any('\t' in v or '\n' in v or '\r' in v for v in x.values()):raise Refusal('invalid_schema','separator in a JSONL field')
        x['_line']=n
        rows.append(x)
    return rows
def main():
    p = Parser(description=__doc__)
    p.add_argument('excerpts', type=Path)
    p.add_argument('--jsonl',action='store_true',help='JSON objects, one per line, without Markdown fencing')
    p.add_argument('--convert',type=Path,help='new raw TSV copy of the JSONL; verification required')
    p.add_argument('--repos', type=Path, required=True)
    p.add_argument('--pages', type=Path, required=True)
    p.add_argument('output', type=Path)
    p.add_argument('--seed', type=int, default=SEED)
    p.add_argument('--decoy-threshold', type=float, default=DECOY_THRESHOLD)
    options_archive(p)
    p.add_argument('--max-sources', type=positive, default=MAX_SOURCES)
    p.add_argument('--max-corpus-bytes', type=positive, default=MAX_CORPUS_BYTES)
    options_table(p)
    options_git(p)
    a = p.parse_args()
    report = {'excerpts_sha256': hashlib.sha256(a.excerpts.read_bytes()).hexdigest() if a.excerpts.is_file() else None, 'excerpts': [], 'decoy': {'tested': 0, 'found': 0, 'unavailable': 0}, 'errors': []}
    try:
        output = distinct_destination(a.output, [a.excerpts])
        for root in (no_links(a.repos), no_links(a.pages)):
            if output.is_relative_to(root):
                raise Refusal('collision', 'report forbidden in the corpus')
        if not math.isfinite(a.decoy_threshold) or a.decoy_threshold < 0:
            raise Refusal('invalid_option', 'finite non-negative decoy threshold required')
        lines = read_jsonl_excerpts(a.excerpts,a.max_bytes,a.max_lines) if a.jsonl else read_excerpts(a.excerpts, a.max_bytes, a.max_lines)
        if a.convert:
            if not a.jsonl:raise ValueError('--convert requires --jsonl')
            with distinct_destination(a.convert,[a.excerpts]).open('x',encoding='utf-8') as f:
                f.write('\t'.join(FIELDS)+'\n')
                for x in lines:f.write('\t'.join(x[k] for k in FIELDS)+'\n')
        rng = random.Random(a.seed)
        with tempfile.TemporaryDirectory(prefix='check-excerpts-') as home:
            corpus = Corpus(a, home)
            for line in lines:
                result = {'excerpt_id': line['excerpt_id'], 'line': line['_line'], 'present': False, 'decoy_source': None, 'present_decoy': False}
                try:
                    if '_error' in line:
                        raise Refusal(line['_error'], f"line {line['_line']} of width incorrect")
                    source = key(line['source_id'])
                    path = relative(line['path'])
                    text = normalise(line['text'])
                    if not text:
                        raise Refusal('empty_excerpt', 'text of excerpt empty')
                    line_range = RANGE.fullmatch(line['lines'])
                    if line_range is None:
                        raise Refusal('invalid_lines', 'invalid line numbers')
                    start, end = int(line_range[1]), int(line_range[2] or line_range[1])
                    files = corpus.load(source)
                    result['source_kind']=corpus.sources[source][0]
                    if path not in files:
                        raise Refusal('missing_path', 'text file absent from the source')
                    content = git_lines(files[path])
                    if start > end or end > len(content):
                        raise Refusal('invalid_lines', 'lines outside the file')
                    passage = '\n'.join(content[start-1:end])
                    result['present'] = check_passage(files, line)
                    if not result['present']:
                        result['error'] = 'excerpt_absent'
                        result['message']=diagnostics(a.excerpts,line['_line'],line['excerpt_id'],'excerpt absent of '+line['source_id']+'/'+line['path']+':'+line['lines'],'correct the text or range then recheck')
                    others = sorted(s for s in corpus.sources if s != source and not corpus.note_refused(s))
                    if others:
                        other = rng.choice(others)
                        result['decoy_source'] = other
                        decoy = corpus.load(other)
                        result['present_decoy'] = any(text in normalise(t) for t in decoy.values())
                        report['decoy']['tested'] += 1
                        report['decoy']['found'] += int(result['present_decoy'])
                    else:
                        report['decoy']['unavailable'] += 1
                except (Refusal, OSError, ValueError, UnicodeError) as e:
                    if '--max-corpus-bytes' in str(e):raise
                    result['error'] = e.code if isinstance(e, Refusal) else 'invalid_source'
                    result['message'] = diagnostics(a.excerpts,line['_line'],line.get('source_id','')+'/'+line.get('path',''),str(e),repair_source(e))
                report['excerpts'].append(result)
            import base64
            refs=[]
            for original,v in sorted(corpus.evidence.items()):
                name=Path(original).name
                if Path(name).suffix not in ('.md','.txt','.tsv','.json'):name+='.json'
                rel=Path(output.stem+'-evidence')/v/name
                target=output.parent/rel
                target.parent.mkdir(parents=True,exist_ok=True)
                data=json.dumps(dict(original_sha256=v,content_base64=base64.b64encode(Path(original).read_bytes()).decode('ascii')),ensure_ascii=False)+'\n'
                if target.exists() and target.read_text()!=data:raise ValueError('copied evidence differs')
                target.write_text(data)
                refs.append(dict(source=rel.as_posix(),sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
            report['sources']=refs
        decoy = report['decoy']
        decoy['ratio'] = decoy['found']/decoy['tested'] if decoy['tested'] else 0.0
        decoy['threshold'] = a.decoy_threshold
        valid = (bool(report['excerpts']) and all(e['present'] and 'error' not in e for e in report['excerpts']) and
                  decoy['ratio'] < a.decoy_threshold)
        report['valid'] = valid
        write_json(output, report)
        for x in report['excerpts']:
            if x.get('message'):print('REFUSED : '+x['message'],file=sys.stderr)
        print(sum(e['present'] for e in report['excerpts']), 'excerpts present out of', len(lines), '; decoys found:', report['decoy']['found'])
        return 0 if valid else 1
    except (Refusal, OSError, ValueError, UnicodeError) as e:
        code = e.code if isinstance(e, Refusal) else 'invalid_input'
        if 'output' in locals() and code != 'collision':
            report['valid'] = False
            report['errors'].append(code)
            try:
                write_json(output, report)
            except (Refusal, OSError, ValueError, UnicodeError):
                pass
        print('REFUSED [' + code + '] : '+diagnostics(a.excerpts,1,'excerpts',str(e),'correct the indicated evidence then recheck'), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
