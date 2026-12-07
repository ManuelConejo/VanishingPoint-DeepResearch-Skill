#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I read_repo.py REPO_DIR OUTPUT [--max-bytes N]. OUTPUT is a new folder of PART-NN.txt files, each below the UTF-8 byte cap including headers. Full tree followed by files numbered N<TAB>. Split a large file into whole-line slices; otherwise exclude it and name it in the tree. Frozen Git repo or frozen gzip/PAX archive, never extracted. --include-list FILE: exact paths or prefixes ending in /. --max-selection-bytes N bounds source_bytes (sum of raw tree sizes). Tree entries may span parts. List binaries, locks, dependencies, submodules and links with their exclusion. Report UTF-8 or latin-1 fallback. No checkout or execution. Return 1 on refusal.'
import sys, argparse, tempfile, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Repo, SafeGit, Refusal, git_lines, options_git, positive, no_links, text_blob, write_json, read_bounded_bytes, relative, Path
from _archives41 import is_archive, open_archive, options_archive
MAX_PART_BYTES, MAX_SELECTION_BYTES = 400000, 900000
MAX_LIST_BYTES, MAX_FILE_BYTES = 16 * 1024 * 1024, 1200000
BINARY_EXTENSIONS = ('.png','.jpg','.jpeg','.gif','.webp','.ico','.bmp','.mp4','.mp3',
    '.wav','.mov','.webm','.woff','.woff2','.ttf','.otf','.zip','.gz','.tar','.tgz','.bz2',
    '.xz','.7z','.pdf','.pyc','.so','.dylib','.dll','.exe','.bin','.wasm','.jar','.class', '.lockb','.db','.sqlite')
LOCKS = ('package-lock.json','pnpm-lock.yaml','yarn.lock','bun.lock','bun.lockb',
    'Cargo.lock','poetry.lock','uv.lock','Gemfile.lock','composer.lock','Pipfile.lock','flake.lock')
DEPENDENCIES = ('node_modules','vendor','.venv','venv','bower_components','__pypackages__')
def exclusion_reason(f, exclusions, extensions, locks, dependencies):
    path = f['path']
    p = Path(path)
    if f['type'] == 'commit':
        return 'sub-module, never followed'
    if f['mode'] == '120000':
        return 'link symbolic, never followed'
    if any(path.startswith(prefix) for prefix in exclusions):
        return 'prefix exclusion'
    if any(d in dependencies for d in p.parts[:-1]):
        return 'dependency'
    if p.name in locks:
        return 'dependency lock'
    if p.suffix.lower() in extensions:
        return 'binary (extension)'
    return None
def split(path, version, lines, cap):
    'Whole-line slices, each below the cap including its header; None if a single line does not fit.'
    numbered = [f'{i}\t{l}\n'.encode('utf-8') for i, l in enumerate(lines, 1)]
    total = len(lines)
    def header(start, end):
        return f'\n=== {path} @{version} (lines {start}-{end} on {total}) ===\n'.encode('utf-8')
    margin, slices, start, current = len(header(total, total)), [], 1, []
    size = 0
    for i, line in enumerate(numbered, 1):
        if margin + len(line) > cap:
            return None
        if current and margin + size + len(line) > cap:
            slices.append(header(start, i - 1) + b''.join(current))
            start, current, size = i, [], 0
        current.append(line)
        size += len(line)
    if current:
        slices.append(header(start, total) + b''.join(current))
    return slices
def main():
    p = Parser(description=__doc__)
    p.add_argument('repo_dir', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--max-bytes', type=positive, default=MAX_PART_BYTES)
    p.add_argument('--max-file-bytes', type=positive, default=MAX_FILE_BYTES)
    p.add_argument('--exclude', action='append', default=[])
    p.add_argument('--binary-extensions', nargs='*', default=BINARY_EXTENSIONS)
    p.add_argument('--locks', nargs='*', default=LOCKS)
    p.add_argument('--dependencies', nargs='*', default=DEPENDENCIES)
    p.add_argument('--tree-only',action='store_true',help='TREE.txt only, without reading blobs or counting the repo as read')
    p.add_argument('--include-list', type=Path)
    p.add_argument('--max-selection-bytes', type=positive, default=MAX_SELECTION_BYTES)
    p.add_argument('--max-list-bytes', type=positive, default=MAX_LIST_BYTES)
    options_archive(p)
    options_git(p)
    a = p.parse_args()
    try:
        source = no_links(a.repo_dir)
        output = no_links(a.output)
        if output.exists() or output.is_relative_to(source) or source.is_relative_to(output):
            raise Refusal('collision', 'new, distinct output folder required')
        choices = None
        if a.include_list is not None:
            listing = no_links(a.include_list)
            if listing.is_relative_to(output):
                raise Refusal('collision', 'inclusion list in the output')
            choices = [l.removesuffix('\r') for l in read_bounded_bytes(listing, a.max_list_bytes).decode('utf-8-sig').split('\n') if l.removesuffix('\r')]
            for c in choices: relative(c[:-1] if c.endswith('/') else c)
            if not choices: raise Refusal('empty_selection', 'list of inclusion empty')
        def selected(path):
            return choices is None or any(path == c or (c.endswith('/') and path.startswith(c)) for c in choices)
        with tempfile.TemporaryDirectory(prefix='reading-repo-') as home:
            repo = open_archive(source, a) if is_archive(source) else Repo(source, SafeGit(a, home))
            if choices is not None and any(not any(f['path'] == c or
                    (c.endswith('/') and f['path'].startswith(c)) for f in repo.files) for c in choices):
                raise Refusal('missing_path', 'selection path or prefix absent')
            read, read_bytes, selection_bytes = 0, 0, 0
            if not a.tree_only:repo.load_blobs(f['path'] for f in repo.files
                               if selected(f['path']) and exclusion_reason(f, a.exclude, a.binary_extensions, a.locks, a.dependencies) is None)
            trees = [f'# Tree complete @{repo.version}\n'.encode()]
            files = []
            for f in repo.files:
                reason = exclusion_reason(f, a.exclude, a.binary_extensions, a.locks, a.dependencies)
                if reason is None and not selected(f['path']): reason = 'outside selection'
                block = None
                if reason is None and a.tree_only:reason='unread, tree only'
                if reason is None:
                    data = repo.blob(f['path'])
                    if b'\x00' in data:
                        reason = 'binary (NULL)'
                    else:
                        text, encoding = text_blob(data)
                        lines = git_lines(text)
                        reason = 'included, ' + encoding
                        block = ('\n=== ' + f['path'] + ' @' + repo.version + f' ({len(lines)} lines) ===\n' +
                                ''.join(f'{i}\t{l}\n' for i, l in enumerate(lines, 1))).encode('utf-8')
                        if len(block) > a.max_bytes:
                            slices = None
                            if len(block) <= a.max_file_bytes:
                                slices = split(f['path'], repo.version, lines, a.max_bytes)
                            if slices is None:
                                reason = ('too large, excluded' if len(block) > a.max_file_bytes
                                         else 'line too long, excluded') + f' ({len(block)} numbered bytes)'
                                block = None
                            else:
                                reason += f', in {len(slices)} slices'
                                block = slices
                if block is not None:
                    read += 1
                    read_bytes += f['bytes']
                    selection_bytes += sum(map(len, block)) if isinstance(block, list) else len(block)
                    if choices is not None and read_bytes > a.max_selection_bytes:
                        raise Refusal('too_big', 'selection exceeds the budget, no file published')
                trees.append(f"{f['bytes']}\t{f['path']}\t[{reason}]\n".encode('utf-8'))
                if isinstance(block, list):
                    files.extend(block)
                elif block is not None:
                    files.append(block)
            if choices is not None:
                total = sum(f['bytes'] for f in repo.files)
                summary = {'chosen_paths':choices, 'read_files':read, 'repo_files':len(repo.files), 'read_bytes':read_bytes,
                         'repo_bytes':total, 'selection_bytes':selection_bytes, 'budget_measure':'bytes_source','budget_bytes':read_bytes,
                         'share_read':read_bytes/total if total else 0}
            blocks = trees + [b'\n# Files whole, lines Git\n'] + files
            parts = []
            current = bytearray()
            for block in blocks:
                if len(block) > a.max_bytes:
                    raise Refusal('too_big', 'numbered file or tree entry exceeds one part')
                if len(current) + len(block) > a.max_bytes:
                    parts.append(bytes(current))
                    current.clear()
                current.extend(block)
            if current:
                parts.append(bytes(current))
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.reading-', dir=output.parent) as temp:
            dir = Path(temp)/'parts'
            dir.mkdir()
            if a.tree_only:(dir/'TREE.txt').write_bytes(b''.join(trees))
            for i, content in enumerate([] if a.tree_only else parts, 1):
                (dir / f'PART-{i:02d}.txt').write_bytes(content)
            if choices is not None: write_json(dir/'SELECTION.json', summary)
            dir.rename(output)
        print(len(parts), 'parts written')
        return 0
    except (Refusal, OSError, ValueError, UnicodeError) as e:
        print('REFUSED [' + (e.code if isinstance(e, Refusal) else 'invalid_input') + '] : ' +
              (str(e) if isinstance(e, Refusal) else 'invalid input or output'), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
