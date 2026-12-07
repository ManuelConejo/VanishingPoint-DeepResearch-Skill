#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I freeze_repo.py HTTPS_URL REPOS_DIR [--version SHA40]. Bare copy with one commit, without history or extraction. receipt.json: origin, version, UTC date, licence (discovered path, null if absent). --file-origin is reserved for tests, replacing transport with file://. Typed refusal on stderr, rc=1; invalid arguments rc=2. New destination required.'
import sys, argparse, hashlib, tempfile, pathlib
sys.dont_write_bytecode=True
from datetime import datetime, timezone
from urllib.parse import urlsplit
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, REPO_CONFIG, Repo, SafeGit, VERSION_REF, Refusal, SHA40, write_json, options_git, no_links, tree_size, Path
LICENCE_PREFIXES, NAME_LENGTH = ('LICENSE', 'LICENCE', 'COPYING', 'COPYRIGHT'), 60
def main():
    p = Parser(description=__doc__)
    p.add_argument('url')
    p.add_argument('repos_dir', type=Path)
    p.add_argument('--version')
    p.add_argument('--file-origin', type=Path, help='local transport reserved for tests')
    p.add_argument('--licence-prefixes', nargs='+', default=LICENCE_PREFIXES)
    p.add_argument('--name-length', type=int, default=NAME_LENGTH)
    options_git(p)
    p.add_argument('--max-bytes', type=int, dest='cap', help='alias of --max-repo-bytes')
    a = p.parse_args()
    try:
        if a.cap is not None:
            if a.cap <= 0:
                raise Refusal('invalid_option', 'strictly positive cap required')
            a.max_repo_bytes = a.cap
        if a.name_length <= 0:
            raise Refusal('invalid_option', 'positive name length required')
        u = urlsplit(a.url)
        if (u.scheme != 'https' or not u.hostname or u.username is not None or
                u.password is not None or u.query or u.fragment or any(c.isspace() for c in a.url)):
            raise Refusal('invalid_origin', 'HTTPS URL without credentials, query or fragment required')
        if a.version is not None and not SHA40.fullmatch(a.version):
            raise Refusal('invalid_version', 'version in 40 lowercase hexadecimal characters required')
        root = no_links(a.repos_dir)
        root.mkdir(parents=True, exist_ok=True)
        from access import check
        check(a.url)
        origin, protocol = a.url, 'https'
        if a.file_origin is not None:
            local = no_links(a.file_origin)
            if not local.is_dir():
                raise Refusal('invalid_origin', 'origin local of test absent')
            origin, protocol = local.as_uri(), 'file'
        with tempfile.TemporaryDirectory(prefix='.freeze-', dir=root) as work:
            work = Path(work)
            home = work / 'home'
            home.mkdir()
            repo = work / 'repo'
            git = SafeGit(a, home)
            git.run(['init', '--quiet', '--bare', '--object-format=sha1', '--template=', str(repo)])
            (repo / 'config').write_text(REPO_CONFIG, encoding='utf-8')
            git.run(['fetch', '--quiet', '--depth=1', '--no-tags', '--no-recurse-submodules',
                          '--no-write-fetch-head', origin, (a.version or 'HEAD') + ':' + VERSION_REF], repo, protocol=protocol, fetch=True)
            version = git.run(['rev-parse', '--verify', VERSION_REF + '^{commit}'], repo).decode().strip()
            if a.version is not None and version != a.version:
                raise Refusal('invalid_version', 'received commit differs from the requested commit')
            reading = Repo(repo, git, version)
            licence = next((f['path'] for f in reading.files if '/' not in f['path'] and f['type'] == 'blob' and
                            f['path'].upper().startswith(tuple(a.licence_prefixes))), None)
            receipt = {'origin': a.url, 'version': version, 'date': datetime.now(timezone.utc).isoformat(), 'licence': licence}
            write_json(repo / 'receipt.json', receipt)
            tree_size(repo, a.max_repo_bytes)
            name = ''.join(c if c.isascii() and (c.isalnum() or c in '-_') else '_' for c in u.path.strip('/'))[:a.name_length] or 'repo'
            name += '_' + hashlib.sha256(a.url.encode()).hexdigest() + '_' + version
            final = root / name
            if final.exists() or final.is_symlink():
                raise Refusal('collision', 'version folder already present')
            repo.rename(final)
        print('Repo frozen:', final.name)
        return 0
    except (Refusal, OSError, ValueError, UnicodeError) as e:
        print('REFUSED [' + (e.code if isinstance(e, Refusal) else 'invalid_input') + '] : ' +
              (str(e) if isinstance(e, Refusal) else 'invalid input or output'), file=sys.stderr)
        return 1
if __name__ == '__main__':
    sys.exit(main())
