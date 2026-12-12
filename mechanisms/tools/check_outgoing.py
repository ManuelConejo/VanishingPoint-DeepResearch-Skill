#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check a text-only mission folder before sending it. No model is called.

TERMS contains one whole-word term per line, =case-sensitive terms, #comments,
and !allowed expressions. Exceptions remove only that expression, never a line.
An empty list declares no private terms. Return 1 on any unsafe/unreadable input.
"""
import argparse
import os
from pathlib import Path
import re
import stat
import sys
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _workspace import Refusal, Workspace, safe as safe_path, require_posix
try:
    require_posix()
except Refusal as error:
    sys.exit('REFUSED: ' + str(error))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import check_keys
sc = check_keys.gw.sc


def safe(path):
    return safe_path(path).absolute()


def secret_value(value):
    if not value or len(value) < 8 or value.lower() in ('true', 'false', 'yes', 'no', 'on', 'off'):
        return False
    try:
        float(value)
        return False
    except ValueError:
        return True


def secret_free(text):
    """Use VP's existing key rule; never print a matched name, value or URL."""
    names = set(check_keys.CATALOGUE) | {'VP_GITHUB_TOKEN'}
    names.update(spec['key'] for spec in check_keys.providers().values()
                 if isinstance(spec.get('key'), str) and spec['key'])
    names.update(name for name in os.environ
                 if re.search(r'(?:^|_)(?:KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)(?:_|$)', name, re.I))
    for name in names:
        if name == 'VP_CONTACT':
            continue
        value = sc.key(name)
        if secret_value(value) and (value in text or urllib.parse.quote(value, safe='') in text):
            raise Refusal('credential in outgoing copy')
    if re.search(r'(?i)authorization\s*:\s*(?:bearer|basic)\b', text):
        raise Refusal('credential in outgoing copy')
    for url in re.findall(r'https?://[^\s<>"\']+', text, re.I):
        if sc.credential_url(url):
            raise Refusal('credential URL in outgoing copy')



def check(terms_path, folder, private):
    terms_path, folder = safe(terms_path), safe(folder)
    if not folder.is_dir() or terms_path.resolve() == folder.resolve() or folder.resolve() in terms_path.resolve().parents:
        raise Refusal('terms must stay outside the mission folder')
    private = safe(private)
    if (folder.resolve() == private.resolve() or folder.resolve() in private.resolve().parents
            or private.resolve() in folder.resolve().parents):
        raise Refusal('private folder must stay outside the mission folder')
    terms, exceptions = [], []
    fs = Workspace(folder)
    terms_file = terms_path.parent.resolve() / terms_path.name
    for line in Workspace(terms_file.parent).read(terms_file).decode('utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line in ('=', '!'):
            raise Refusal('empty term or exception')
        if line.startswith('!'):
            exceptions.append(line[1:])
        else:
            sensitive = line.startswith('=')
            term = line[1:] if sensitive else line
            pattern = r'\s+'.join(re.escape(word) for word in term.split())
            terms.append(re.compile(r'(?<![^\W_])' + pattern + r'(?![^\W_])',
                                    0 if sensitive else re.I))

    def scan(text):
        secret_free(text)
        for expression in sorted(exceptions, key=len, reverse=True):
            text = re.sub(re.escape(expression), '', text, flags=re.I)
        if any(term.search(text) for term in terms):
            raise Refusal('forbidden term in outgoing copy')

    scan(folder.name)
    count = 0
    def fail(error):
        raise error
    for directory, dirs, files in os.walk(folder, followlinks=False, onerror=fail):
        for name in dirs + files:
            path = safe(Path(directory) / name)
            scan(str(path.relative_to(folder)))
            if not (path.is_dir() or stat.S_ISREG(path.stat().st_mode)):
                raise Refusal('non-regular object forbidden')
            if path.is_dir():
                continue
            if path.suffix.lower() == '.key':
                raise Refusal('credential file in outgoing copy')
            data = fs.read(path)
            text = data.decode('utf-8')
            if any(ord(c) < 32 and c not in '\n\r\t\f' for c in text):
                raise Refusal('binary content forbidden')
            scan(text)
            count += 1
    if not count:
        raise Refusal('empty outgoing folder')
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('terms', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--private', type=Path, required=True, help='private run folder, excluded from every mission')
    args = parser.parse_args()
    try:
        print('Outgoing text files checked:', check(args.terms, args.folder, args.private))
    except (OSError, ValueError) as error:
        parser.exit(1, 'REFUSED: ' + (str(error) if isinstance(error, Refusal) else 'unsafe outgoing input') + '\n')


if __name__ == '__main__':
    main()
