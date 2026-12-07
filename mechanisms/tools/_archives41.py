# SPDX-License-Identifier: Apache-2.0
'Read gzip/PAX archives in memory, without extraction or Git calls.'
import sys, pathlib, gzip, hashlib, io, re, tarfile, zlib
sys.dont_write_bytecode=True
from pathlib import PureWindowsPath
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Refusal, SHA40, read_json, read_bounded_bytes, positive, relative, no_links, Path
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_UNPACKED_BYTES = 256 * 1024 * 1024
MAX_MEMBER_BYTES, MAX_MEMBERS, ARCHIVE_NAME = 32 * 1024 * 1024, 100000, 'archive.tar.gz'
def options_archive(p):
    p.add_argument('--max-archive-bytes', type=positive, default=MAX_ARCHIVE_BYTES)
    p.add_argument('--max-unpacked-bytes', type=positive, default=MAX_UNPACKED_BYTES)
    p.add_argument('--max-member-bytes', type=positive, default=MAX_MEMBER_BYTES)
    p.add_argument('--max-members', type=positive, default=MAX_MEMBERS)
class Archive:
    def __init__(self, data, a, prefix=''):
        if len(data) > a.max_archive_bytes:
            raise Refusal('too_big', 'compressed archive exceeds the cap')
        if not isinstance(prefix, str):
            raise Refusal('invalid_receipt', 'non-text archive prefix')
        if prefix:
            relative(prefix.rstrip('/'))
            prefix = prefix.rstrip('/')+'/'
        self.files = []
        self.blobs = {}
        self.version = None
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
                raw = g.read(a.max_unpacked_bytes + 1)
            if len(raw) > a.max_unpacked_bytes:
                raise Refusal('too_big', 'decompressed stream exceeds the cap')
            with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as t:
                self.version = t.pax_headers.get('comment')
                if not isinstance(self.version, str) or not SHA40.fullmatch(self.version):
                    raise Refusal('invalid_version', 'commit absent or invalid in the global PAX comment')
                total, names, directories = 0, set(), set()
                for count, m in enumerate(t, 1):
                    if count > a.max_members:
                        raise Refusal('too_big', 'too many archive members')
                    name = relative(m.name.rstrip('/') if m.isdir() else m.name)
                    if PureWindowsPath(name).drive:
                        raise Refusal('invalid_path', 'path of disk absolute forbidden')
                    if name in names:
                        raise Refusal('invalid_archive', 'duplicate archive member')
                    names.add(name)
                    if not (m.isfile() or m.isdir()) or m.issparse():
                        raise Refusal('forbidden_member', 'links, devices and special members forbidden')
                    if m.isdir(): directories.add(name)
                    if m.size < 0: raise Refusal('invalid_archive', 'negative size')
                    if m.size > a.max_member_bytes:
                        raise Refusal('too_big', 'member exceeds the cap')
                    total += m.size
                    if total > a.max_repo_bytes:
                        raise Refusal('too_big', 'total content exceeds the cap')
                    if prefix:
                        if m.isdir() and name+'/' == prefix: continue
                        if not name.startswith(prefix):
                            raise Refusal('invalid_path', 'member outside the announced prefix')
                        path = relative(name[len(prefix):])
                    else: path = name
                    if m.isdir(): continue
                    with t.extractfile(m) as f:
                        content = f.read(a.max_member_bytes + 1)
                    if len(content) != m.size:
                        raise Refusal('invalid_archive', 'inconsistent member size')
                    self.blobs[path] = content
                    self.files.append({'path':path, 'mode':'100755' if m.mode & 0o111 else '100644', 'type':'blob', 'bytes':len(content)})
                regular = names - directories
                if any('/'.join(n.split('/')[:i]) in regular for n in names for i in range(1, len(n.split('/')))):
                    raise Refusal('invalid_archive', 'paths of members in collision')
                if t.pax_headers.get('comment') != self.version:
                    raise Refusal('invalid_version', 'global version changed in the archive')
        except (tarfile.TarError, EOFError, OSError, ValueError, zlib.error) as e:
            raise Refusal('invalid_archive', 'archive gzip/PAX unreadable') from None
        self.prefix_detected=''
        roots={f['path'].split('/')[0] for f in self.files}
        if not prefix and len(roots)==1:
            root=next(iter(roots))
            if re.search('-(?:HEAD|main|master|[a-fA-F0-9]{40})$',root) and all('/' in f['path'] for f in self.files):
                self.prefix_detected=root+'/'
                self.blobs={n[len(self.prefix_detected):]:v for n,v in self.blobs.items()}
                for f in self.files:f['path']=f['path'][len(self.prefix_detected):]
        self.files.sort(key=lambda f: f['path'].encode('utf-8'))
    def load_blobs(self, paths):
        for path in paths:
            if path not in self.blobs: raise Refusal('missing_path', 'member absent')
    def blob(self, path):
        self.load_blobs([path])
        return self.blobs[path]
def open_archive(dir, a):
    dir = no_links(dir)
    receipt = read_json(dir/'receipt.json')
    if not isinstance(receipt, dict) or receipt.get('track') != 'archive':
        raise Refusal('invalid_receipt', 'archive receipt required')
    data = read_bounded_bytes(dir/ARCHIVE_NAME, a.max_archive_bytes)
    if hashlib.sha256(data).hexdigest() != receipt.get('archive_sha256'):
        raise Refusal('invalid_hash', 'archive differs from its receipt')
    archive = Archive(data, a, receipt.get('archive_prefix', ''))
    if archive.version != receipt.get('version'):
        raise Refusal('invalid_version', 'version differs from the receipt')
    return archive
def is_archive(dir):
    receipt = read_json(Path(dir)/'receipt.json')
    if not isinstance(receipt, dict): raise Refusal('invalid_receipt', 'unstructured receipt')
    return receipt.get('track') == 'archive'
if __name__ == '__main__':
    import argparse
    Parser(description=__doc__).parse_args()
