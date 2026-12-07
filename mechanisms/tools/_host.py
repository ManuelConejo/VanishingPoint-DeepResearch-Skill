# SPDX-License-Identifier: Apache-2.0
"""Host integration only: use VP key resolution and broker; never store credentials.

Role: internal library, no standalone action. Return codes: 0 help; 1 error; 2 usage.
"""
import json
import pathlib
import sys
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
HOST = pathlib.Path(__file__).resolve().parents[2]
sys.path.append(str(HOST / 'tools'))
import code_sources as sc
import check_keys

PLUGINS = [str(HOST / 'plugins' / (n + '.md')) for n in ('code', 'cs-ai')]


def github_key():
    try:
        return sc.read_token() or ''
    except ValueError:
        return ''


def credential(url):
    host = urllib.parse.urlsplit(url).hostname
    if host in ('api.github.com', '127.0.0.1'):
        return 'VP_GITHUB_TOKEN', github_key()
    if host == 'api.openalex.org':
        return 'OPENALEX_KEY', sc.key('OPENALEX_KEY') or ''
    return '', ''


def paper_request(url):
    name, token = credential(url)
    if token:
        url += ('&' if '?' in url else '?') + 'api_key=' + urllib.parse.quote(token)
    return urllib.request.Request(url, headers={'User-Agent': 'bibliography/1.0'})


def paper_json(response):
    token = sc.key('OPENALEX_KEY') or ''
    def scrub(value):
        if isinstance(value, str):
            return value.replace(token, '[key masked]') if token else value
        if isinstance(value, list):
            return [scrub(v) for v in value]
        if isinstance(value, dict):
            return {scrub(k): scrub(v) for k, v in value.items()}
        return value
    return scrub(json.load(response))


def snapshot():
    return check_keys.report(PLUGINS)


if __name__ == '__main__':
    import argparse
    argparse.ArgumentParser(description=__doc__).parse_args()
