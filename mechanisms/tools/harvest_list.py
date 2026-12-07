#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I harvest_list.py OWNER/NAME OUTPUT.tsv [--api-address URL] [--reference REF] [--archive-prefix DIR/]. Read a gzip/PAX archive with commit in the global comment; one attempt, no redirects, extraction or archive retained on disk. Read every text member, including extensionless files: no NUL or binary controls, UTF-8 or latin-1 fallback like other tools. Columns: repo, file, citations (occurrences in that file). Links to repo subpaths count for the repo; normalise case and .git suffix. Exclude the example paths and names listed below; replace with --excluded-paths CSV and --example-names CSV (empty allowed). --api-address replaces the download origin, then /OWNER/NAME/tar.gz/REF is appended. HTTP permitted only on 127.0.0.1 for tests. Any refusal or cap preserves existing output; keys are never retained.'
import sys, argparse, re, pathlib
sys.dont_write_bytecode=True
from collections import Counter
from urllib.parse import quote
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, MAX_REPO_BYTES, Refusal, write_tsv, positive, relative, no_links, text_blob, Path
from _archives41 import Archive, MAX_ARCHIVE_BYTES, options_archive
from _interface41 import ERRORS, Interface, show_refusal, repo_name, options_interface
EXCLUDED_PATHS = ( 'about', 'account', 'apps', 'blog', 'codespaces', 'collections', 'contact',
    'customer-stories', 'discussions', 'enterprise', 'events', 'explore', 'features', 'issues', 'join', 'login', 'logout', 'marketplace', 'new',
    'notifications', 'organizations', 'orgs', 'pricing', 'pulls', 'search',
    'security', 'settings', 'site', 'sponsors', 'topics', 'trending', 'users', )
# Source placeholder spellings are matched data; preserve the frozen vocabulary.
EXAMPLE_NAMES = ( 'owner', 'repo', 'repository', 'username', 'your-username', 'your-org',
    'your-repo', 'example', 'proprietaire', 'votre-nom', 'votre-depot', )
API_ADDRESS, REFERENCE, MAX_CITATIONS = 'https://codeload.github.com', 'HEAD', 100000
FIELDS = ('repo', 'file', 'citations')
REPO_LINK = re.compile( '(?<![A-Za-z0-9_.@/:-])(?:https?://)?(?:www\\.)?github\\.com/' '([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)', re.IGNORECASE)
def harvest(archive, a):
    excluded_paths = {s.strip().lower() for s in a.excluded_paths.split(',') if s.strip()}
    example_names = {s.strip().lower() for s in a.example_names.split(',') if s.strip()}
    counts, count = Counter(), 0
    for file in archive.files:
        path = file['path']
        data = archive.blob(path)
        if b'\x00' in data or any(c < 32 and c not in (9, 10, 12, 13) for c in data):
            continue
        text, _ = text_blob(data)
        for m in REPO_LINK.finditer(text):
            count += 1
            if count > a.max_citations:
                raise Refusal('too_big', 'citation count exceeds the cap')
            owner = m[1].lower()
            name = m[2].lower().rstrip('.,').removesuffix('.git')
            if owner in excluded_paths or owner in example_names or name in example_names:
                continue
            if not name or name in ('.', '..'):
                continue
            repo = repo_name(owner + '/' + name)
            counts[repo, path] += 1
    return [[d, f, n] for (d, f), n in sorted(counts.items())]
def main():
    p = Parser(description=__doc__)
    p.add_argument('repo')
    p.add_argument('output', type=Path)
    p.add_argument('--reference', default=REFERENCE)
    p.add_argument('--archive-prefix', default='')
    p.add_argument('--excluded-paths', default=','.join(EXCLUDED_PATHS))
    p.add_argument('--example-names', default=','.join(EXAMPLE_NAMES))
    p.add_argument('--max-citations', type=positive, default=MAX_CITATIONS)
    p.add_argument('--max-repo-bytes', type=positive, default=MAX_REPO_BYTES)
    options_interface(p, API_ADDRESS)
    p.set_defaults(max_bytes=MAX_ARCHIVE_BYTES)
    options_archive(p)
    a = p.parse_args()
    try:
        interface = Interface(a, values=(a.repo, a.output, a.reference, a.archive_prefix, a.excluded_paths, a.example_names))
        repo = repo_name(a.repo)
        relative(a.reference)
        if a.archive_prefix:
            relative(a.archive_prefix.rstrip('/'))
        output = no_links(a.output)
        url = interface.base + '/' + repo + '/tar.gz/' + quote(a.reference, safe='')
        data = interface.read(url, 'application/gzip', min(a.max_bytes, a.max_archive_bytes))
        archive = Archive(data, a, a.archive_prefix)
        if interface.secret and (interface.secret.encode() in data or any(interface.secret.encode() in b for b in archive.blobs.values()) or
                any(interface.secret in f['path'] for f in archive.files)):
            raise Refusal('exposed_key', 'key reflected in the archive; writing forbidden')
        lines = harvest(archive, a)
        for line in lines:
            interface.protect(*line)
        write_tsv(output, FIELDS, lines)
        print(len(lines), 'repo/file pairs harvested')
        return 0
    except ERRORS as e:
        return show_refusal(e)
if __name__ == '__main__':
    sys.exit(main())
