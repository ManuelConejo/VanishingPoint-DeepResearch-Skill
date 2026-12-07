# SPDX-License-Identifier: Apache-2.0
'Hashes and paths of evidence. None network.'
import sys, hashlib, json, shutil, tempfile, re, pathlib
sys.dont_write_bytecode=True
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from _tools2 import Parser, Path
from common_v4 import safe_path
def reference(p):
    p=safe_path(p)
    if not p.is_file():
        raise ValueError('evidence absent: '+str(p))
    return dict(source=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
def check_reference(ref,base=None):
    p=Path(ref['source'])
    if base is not None and not p.is_absolute():p=Path(base)/p
    p=safe_path(p)
    if reference(p)['sha256'] != ref['sha256']:
        raise ValueError('hash differs: '+str(p))
    return p
def relative(name):
    p=Path(name)
    if not name or p.is_absolute() or '..' in p.parts or '\\' in name:
        raise ValueError('relative path required: '+name)
    return p
if __name__ == '__main__':
    import argparse
    Parser(description=__doc__).parse_args()
