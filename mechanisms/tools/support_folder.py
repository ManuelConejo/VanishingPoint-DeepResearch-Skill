# SPDX-License-Identifier: Apache-2.0
'Reading copy of the commit checked by Corpus; no studied code executed.'
import sys, hashlib, json, pathlib
sys.dont_write_bytecode=True
from pathlib import PurePosixPath
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, relative, no_links, Path
MAX_TREE_BYTES, SECONDS_PER_PAIR = 256 * 1024 * 1024, 600
FALLBACK = 'window only check: weak results may come from a procedure spread across several files'
def prepare_tree(corpus, source, paths, a, work, final):
    corpus.load(source)
    files = corpus.raw[source]
    total = sum(len(v) for v in files.values())
    retained, mode = set(files), 'complete'
    if total > a.max_tree_bytes:
        mode = 'part and modules'
        candidates=[a.selections/(source+'.txt')]+[a.selections/(c+'.txt') for c in sorted(getattr(a,'selection_aliases',{}).get(source,set()))]
        selections=[no_links(p) for p in candidates if p.is_file()]
        if not selections:
            raise ValueError('tree exceeds MAX_TREE_BYTES: supply the share read in '+str(candidates[0]))
        choices = [relative(x.strip().rstrip('/')) for selection in selections for x in selection.read_text(encoding='utf-8').splitlines() if x.strip()]
        if not choices or any(not any(n == c or n.startswith(c+'/') for n in files) for c in choices):
            raise ValueError('selection absent from the frozen repo: '+', '.join(map(str, selections)))
        read = {n for n in files if any(n == c or n.startswith(c+'/') for c in choices)} | set(paths)
        modules = {str(PurePosixPath(n).parent) for n in read}
        retained = {n for n in files if n in read or any( ('/' not in n if m == '.' else n.startswith(m+'/')) for m in modules)}
    root = work / 'repos' / source
    root.mkdir(parents=True)
    hashes = {}
    for name in sorted(retained):
        p=root/relative(name)
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(files[name])
        p.chmod(0o444)
        hashes[name]=hashlib.sha256(files[name]).hexdigest()
    for p in sorted(root.rglob('*'),key=lambda p:len(p.parts),reverse=True):
        if p.is_dir():p.chmod(0o555)
    root.chmod(0o555)
    return dict(dir='../repos/'+source,mode=mode,version=corpus.versions[source], files=hashes,omitted=sorted(set(files)-retained),repo_bytes=total,
        provided_bytes=sum(len(files[n]) for n in retained),MAX_TREE_BYTES=a.max_tree_bytes,
        limit='MAX_TREE_BYTES exceeded: share read and the same modules; this subset may exceed the bound' if mode!='complete' else '')
def check_context(c,base=None):
    'Fact classes also recheck the copy actually supplied to the checker.'
    from evidence import check_reference
    if base is not None and c.get('sources'):
        b=Path(base)
        root=b.parent if b.name=='tally' else b
        check=Path(c['sources'][0]['source']).parent.name
        private=root.parent/(root.name+'-private-sources')/(check+'.json')
        if private.is_file():
            for ref in json.loads(private.read_text())['sources']:check_reference(ref)
    for ref in c.get('original_sources',[]):
        original=check_reference(ref,base)
        for source in json.loads(original.read_text())['sources']:check_reference(source)
    for ref in c['sources']:
        p=check_reference(ref,base)
        if p.name=='SOURCES.json':
            table=json.loads(p.read_text(encoding='utf-8'))
            definition=table.get('definitions')
            if definition:check_reference(dict(source=str(p.parent/relative(definition['source'])),sha256=definition['sha256']))
            for source in table['sources']:
                check_reference(dict(source=str(p.parent/relative(source['source'])),sha256=source['sha256']))
    if c.get('check_mode')=='frozen repo':
        manifest=check_reference(c['tree'],base)
        a=json.loads(manifest.read_text(encoding='utf-8'))
        root=no_links(manifest.parent/a['dir'])
        for name,sha in a['files'].items():
            p=no_links(root/relative(name))
            if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
                raise ValueError('check tree modified: '+name)
if __name__=='__main__':
    import argparse
    Parser(description=__doc__).parse_args()
