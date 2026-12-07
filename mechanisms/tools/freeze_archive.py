#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Usage: python3 -I freeze_archive.py HTTPS_URL REPOS_DIR. Direct .tar.gz/.tgz URL or repo URL completed with /archive/HEAD.tar.gz. One attempt; reject all redirects. Preserve the archive without extraction. Version: global PAX comment. --api-address substitutes test transport (HTTP 127.0.0.1 allowed). --archive-prefix DIR/ explicitly removes a wrapper folder while reading, without altering the archive.'
import sys, argparse, hashlib, tempfile, pathlib
sys.dont_write_bytecode=True
from datetime import datetime, timezone
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, MAX_REPO_BYTES, Refusal, duration, write_json, positive, no_links, Path
from _archives41 import Archive, ARCHIVE_NAME, options_archive
from _interface41 import TIMEOUT, ERRORS, Interface, address, report
ARCHIVE_SUFFIX = '/archive/HEAD.tar.gz'
def main():
    p = Parser(description=__doc__)
    p.add_argument('url')
    p.add_argument('repos_dir', type=Path)
    p.add_argument('--archive-prefix', default='')
    p.add_argument('--archive-suffix', default=ARCHIVE_SUFFIX)
    p.add_argument('--api-address')
    p.add_argument('--timeout', type=duration, default=TIMEOUT)
    p.add_argument('--max-repo-bytes', type=positive, default=MAX_REPO_BYTES)
    options_archive(p)
    a = p.parse_args()
    try:
        address(a.url, local=False)
        if a.api_address is None:
            origin = a.url.rstrip('/')
            a.api_address = origin if origin.endswith(('.tar.gz', '.tgz')) else origin.removesuffix('.git')+a.archive_suffix
        interface = Interface(a, values=(a.url, a.repos_dir, a.archive_prefix))
        root = no_links(a.repos_dir)
        data = interface.read(interface.base, 'application/gzip', a.max_archive_bytes)
        archive = Archive(data, a, a.archive_prefix)
        if interface.secret and (interface.secret.encode() in data or any(interface.secret.encode() in b for b in archive.blobs.values())):
            raise Refusal('exposed_key', 'key reflected in the archive; preservation forbidden')
        receipt = {'origin':a.url, 'version':archive.version, 'date':datetime.now(timezone.utc).isoformat(),
                'archive_sha256':hashlib.sha256(data).hexdigest(), 'track':'archive', 'archive_prefix':a.archive_prefix}
        final = root/('archive_'+hashlib.sha256(a.url.encode()).hexdigest()+'_'+archive.version)
        if final.exists() or final.is_symlink(): raise Refusal('collision', 'version already present')
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.freeze-archive-', dir=root) as temp:
            dir = Path(temp)/'repo'
            dir.mkdir()
            (dir/ARCHIVE_NAME).write_bytes(data)
            write_json(dir/'receipt.json', receipt)
            dir.rename(final)
        print('Archive frozen:', final.name)
        return 0
    except ERRORS as e:
        report(e)
        return 1
if __name__ == '__main__': sys.exit(main())
