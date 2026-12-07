#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
'Internal primitives for the six version 2 tools: strict TSV and bounded Git reading. No studied repo module is imported. No tree is extracted.'
import sys, argparse, csv, io, json, math, os, re, shutil, signal, stat, subprocess, tempfile, time
sys.dont_write_bytecode=True
from pathlib import Path
try:
    import resource
except ImportError:
    resource = None
MAX_TABLE_BYTES, MAX_TABLE_LINES = 16 * 1024 * 1024, 100000
MAX_REPO_BYTES = 256 * 1024 * 1024
MAX_GIT_OUTPUT_BYTES = 16 * 1024 * 1024
MAX_GIT_INPUT_BYTES = 16 * 1024 * 1024
MAX_BLOB_BATCH_BYTES = MAX_REPO_BYTES + 128
MAX_GIT_MEMORY, GIT_TIMEOUT, FETCH_TIMEOUT, CHECK_INTERVAL = 1024 * 1024 * 1024, 30.0, 120.0, 0.02
VERSION_REF = 'refs/versions/frozen'
SHA40 = re.compile('[0-9a-f]{40}')
REPO_CONFIG = '[core]\n\trepositoryformatversion = 0\n\tbare = true\n\tfilemode = true\n'
PROXY_VARIABLES = ('https_proxy', 'HTTPS_PROXY', 'no_proxy', 'NO_PROXY')
CONFIG_GIT = ( 'core.hooksPath=' + os.devnull, 'core.fsmonitor=false', 'core.attributesFile=' + os.devnull, 'credential.helper=',
    'protocol.allow=never', 'protocol.version=2', 'submodule.recurse=false', 'fetch.recurseSubmodules=false', 'fetch.fsckObjects=true',
    'transfer.fsckObjects=true', 'receive.fsckObjects=true', 'gc.auto=0', 'maintenance.auto=false', 'core.pager=cat', 'core.bare=true',
    'core.logAllRefUpdates=false', 'fetch.writeCommitGraph=false', 'http.followRedirects=false', 'http.sslVerify=true', )
class Parser(argparse.ArgumentParser):
    'Shared help derived from the arguments actually accepted.'
    def format_help(self):
        tool = Path(self.prog.split()[0]).stem
        description = self.description
        self.description = 'Role: ' + (description or 'Command ' + self.prog)
        codes = '0 success; 1 refusal or error; 2 invalid usage or argument validation refused.'
        specific = { 'budget': '0 budget achievable; 1 forbidden plan; 2 budget exceeded or invalid arguments.',
            'judgment': '0 decisions produced; 1 invalid evidence; 2 arbitration required, uncalibrated decoy or invalid arguments.',
            'support': '0 compliant check; 1 invalid evidence; 2 corrections required or invalid arguments.',
            'fold_back_additions': '0 additions verified; 1 invalid evidence; 2 partial refusals or invalid arguments.',
            'normalise_bibliography': '0 complete normalisation; 1 anomalies or excluded rows; 2 invalid input or arguments.', }
        epilogue = self.epilog
        self.epilog = (epilogue or '') + '\nReturn codes: ' + specific.get(tool, codes)
        try:
            help = super().format_help()
            required = [a.dest for a in self._actions if a.required]
            if required:
                help += '\nRequired arguments: ' + ', '.join(required) + '.\n'
        finally:
            self.description = description
            self.epilog = epilogue
        for action in self._actions:
            if isinstance(action, argparse._SubParsersAction):
                for name, command in action.choices.items():
                    help += '\nCommand ' + name + ' :\n' + command.format_help()
        return help

class Refusal(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)
def positive(value):
    n = int(value)
    if n <= 0:
        raise argparse.ArgumentTypeError('strictly positive integer required')
    return n
def duration(value):
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError('finite positive duration required')
    return n
def no_links(path):
    p = Path(path).absolute()
    if any(x.is_symlink() for x in (p, *p.parents)):
        raise Refusal('invalid_path', 'linked path forbidden')
    return p
def relative(text):
    if not text or text.startswith('/') or any(c in text for c in '\\\x00\n\r\t'):
        raise Refusal('invalid_path', 'invalid relative path')
    if any(p in ('', '.', '..') for p in text.split('/')):
        raise Refusal('invalid_path', 'invalid relative component')
    return text
def key(text):
    relative(text)
    if '/' in text:
        raise Refusal('invalid_source', 'source identifier is not simple')
    return text
def read_bounded_bytes(path, maximum):
    p = no_links(path)
    if not p.is_file():
        raise Refusal('invalid_file', 'regular file required')
    with p.open('rb') as f:
        data = f.read(maximum + 1)
    if len(data) > maximum:
        raise Refusal('too_big', 'file exceeds the byte cap')
    return data
def read_json(path, maximum=MAX_TABLE_BYTES):
    return json.loads(read_bounded_bytes(path, maximum).decode('utf-8'))
def read_tsv(path, fields, maximum=MAX_TABLE_BYTES, max_lines=MAX_TABLE_LINES):
    data = read_bounded_bytes(path, maximum).decode('utf-8-sig')
    csv.field_size_limit(maximum)
    reader = csv.DictReader(io.StringIO(data, newline=''), delimiter='\t', strict=True)
    names = reader.fieldnames
    if not names or len(set(names)) != len(names) or not set(fields) <= set(names):
        raise Refusal('invalid_schema', 'missing or duplicate TSV columns: ' + ', '.join(fields))
    lines = []
    try:
        for i, line in enumerate(reader, 2):
            if len(lines) >= max_lines:
                raise Refusal('too_big', 'too of lines TSV')
            if None in line or any(v is None for v in line.values()):
                raise Refusal('invalid_schema', f'line TSV {i} of width incorrect')
            lines.append(line)
    except csv.Error:
        raise Refusal('invalid_schema', 'invalid TSV syntax') from None
    return lines
def index_unique(lines, field):
    result = {}
    for line in lines:
        identifier = line[field]
        if not identifier.strip() or identifier in result:
            raise Refusal('invalid_identifier', f'{field} empty or duplicate')
        result[identifier] = line
    return result
def distinct_destination(output, inputs):
    p = no_links(output)
    if p in [no_links(x) for x in inputs]:
        raise Refusal('collision', 'output identical to an input')
    return p
def write_tsv(path, fields, lines):
    p = no_links(path)
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(fields)
        w.writerows(lines)
def write_json(path, value):
    no_links(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
def options_table(p):
    p.add_argument('--max-bytes', type=positive, default=MAX_TABLE_BYTES, help='cap per TSV/JSON/page input')
    p.add_argument('--max-lines', type=positive, default=MAX_TABLE_LINES)
def options_git(p):
    p.add_argument('--max-repo-bytes', type=positive, default=MAX_REPO_BYTES, help='repo disk cap and total decompressed file cap')
    p.add_argument('--max-git-output', type=positive, default=MAX_GIT_OUTPUT_BYTES)
    p.add_argument('--max-git-memory', type=positive, default=MAX_GIT_MEMORY)
    p.add_argument('--git-timeout', type=duration, default=GIT_TIMEOUT)
    p.add_argument('--fetch-timeout', type=duration, default=FETCH_TIMEOUT)
    p.add_argument('--check-interval', type=duration, default=CHECK_INTERVAL)
def git_lines(text):
    'Only LF counts; a terminal LF does not create an extra line.'
    if not text:
        return []
    lines = text.split('\n')
    return lines[:-1] if lines[-1] == '' else lines
def text_blob(data):
    'Strict UTF-8, with explicit latin-1 fallback shared by reading and excerpts.'
    try:
        return data.decode('utf-8'), 'UTF-8'
    except UnicodeDecodeError:
        return data.decode('latin-1'), 'latin-1'
def stop(proc):
    try:
        if hasattr(os, 'killpg'):
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except ProcessLookupError:
        pass
    proc.wait()
def tree_size(root, maximum, hash=None, changing=False):
    total = 0
    for dir, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = Path(dir) / name
            try:
                status = p.lstat()
            except FileNotFoundError:
                if changing:
                    continue
                raise Refusal('invalid_repo', 'object disappeared from the frozen repo') from None
            if stat.S_ISLNK(status.st_mode):
                raise Refusal('invalid_repo', 'link in Git metadata')
            if stat.S_ISREG(status.st_mode):
                total += status.st_size
            elif not stat.S_ISDIR(status.st_mode):
                raise Refusal('invalid_repo', 'special object in the repo')
            if hash is not None:
                hash.append((str(p), status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns))
            if total > maximum:
                raise Refusal('too_big', 'repo exceeds the disk cap')
    return total
class SafeGit:
    'Environment built from scratch; argument lists, bounded timeouts and outputs. Temporary output files avoid loading an unbounded Git stream. Memory is limited with prlimit where available.'
    def __init__(self, options, home):
        self.a = options
        self.home = no_links(home)
        self.executable = shutil.which('git')
        self.repos_checked = {}
        if not self.executable:
            raise Refusal('missing_git', 'command git missing')
    def run(self, arguments, repo=None, protocol='none', fetch=False, cap=None, input=None):
        if input is not None:
            if not isinstance(input, bytes):
                raise Refusal('invalid_input', 'Git input in bytes required')
            if len(input) > MAX_GIT_INPUT_BYTES:
                raise Refusal('too_big', 'Git input exceeds the cap')
        service_url=next((x for x in arguments if isinstance(x,str) and x.startswith('https://')),None) if fetch and protocol=='https' else None
        if service_url:
            from access import check
            check(service_url)
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home), 'LC_ALL': 'C',
               'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_SYSTEM': os.devnull, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_ATTR_NOSYSTEM': '1',
               'GIT_TERMINAL_PROMPT': '0', 'GIT_ALLOW_PROTOCOL': protocol, 'GIT_PROTOCOL_FROM_USER': '0', 'GIT_LFS_SKIP_SMUDGE': '1',
               'GIT_NO_REPLACE_OBJECTS': '1', 'GIT_LITERAL_PATHSPECS': '1',
               'GIT_OPTIONAL_LOCKS': '0', 'GIT_PAGER': 'cat', 'GIT_CEILING_DIRECTORIES': str(self.home)}
        if protocol == 'https':
            env.update({k: os.environ[k] for k in PROXY_VARIABLES if os.environ.get(k)})
        conf = [*CONFIG_GIT, 'protocol.' + protocol + '.allow=always']
        argv = [self.executable, *[x for c in conf for x in ('-c', c)]]
        if repo is not None:
            argv += ['--git-dir=' + str(repo)]
        argv += list(arguments)
        timeout = self.a.fetch_timeout if fetch else self.a.git_timeout
        cap = self.a.max_git_output if cap is None else cap
        with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as error, \
                tempfile.TemporaryFile() as input_git:
            if input is not None:
                input_git.write(input)
                input_git.seek(0)
            try:
                proc = subprocess.Popen(argv, cwd=self.home, env=env, stdin=input_git if input is not None else subprocess.DEVNULL,
                                        stdout=output, stderr=error, start_new_session=True)
            except OSError:
                raise Refusal('missing_git', 'impossible of run git') from None
            if resource is not None and hasattr(resource, 'prlimit'):
                try:
                    resource.prlimit(proc.pid, resource.RLIMIT_AS, (self.a.max_git_memory, self.a.max_git_memory))
                except (OSError, ValueError):
                    pass
            start = time.monotonic()
            try:
                while True:
                    finished = proc.poll() is not None
                    if os.fstat(output.fileno()).st_size > cap or os.fstat(error.fileno()).st_size > self.a.max_git_output:
                        raise Refusal('too_big', 'Git output exceeds the cap')
                    if fetch:
                        tree_size(repo, self.a.max_repo_bytes, changing=True)
                    if finished:
                        break
                    if time.monotonic() - start > timeout:
                        raise Refusal('timeout_exceeded', 'Git timeout exceeded')
                    time.sleep(self.a.check_interval)
            except BaseException:
                stop(proc)
                raise
            if proc.returncode:
                if service_url:
                    from access import note_refusal
                    error.seek(0)
                    message=error.read(self.a.max_git_output).decode('utf-8','replace')
                    status=re.search('(?:HTTP[^\\n]{0,40}|returned error:)[^\\d]*(403|429)\\b',message,re.I)
                    if status:note_refusal(service_url,int(status[1]))
                raise Refusal('retrieval_refused' if fetch else 'git_failure', 'Git command refused')
            output.seek(0)
            return output.read(cap + 1)
class Repo:
    'Only bare copies produced here, with a fixed local configuration. Reject alternates, replacements, links and added configuration BEFORE any Git call. fsck also checks reads, without network.'
    def __init__(self, dir, git, version=None):
        self.dir = no_links(dir)
        self.git = git
        hash = []
        tree_size(self.dir, git.a.max_repo_bytes, hash)
        hash = tuple(sorted(hash))
        if read_bounded_bytes(self.dir / 'config', git.a.max_git_output).decode('utf-8') != REPO_CONFIG:
            raise Refusal('invalid_repo', 'local Git configuration modified')
        for name in ('objects/info/alternates', 'objects/info/http-alternates', 'info/grafts', 'commondir', 'refs/replace', 'worktrees'):
            if (self.dir / name).exists():
                raise Refusal('invalid_repo', 'redirect Git forbidden')
        if version is None:
            self.receipt = read_json(self.dir / 'receipt.json', git.a.max_git_output)
            if not isinstance(self.receipt, dict):
                raise Refusal('invalid_receipt', 'unstructured repo receipt')
            version = self.receipt.get('version')
        if not isinstance(version, str) or not SHA40.fullmatch(version):
            raise Refusal('invalid_version', 'version SHA40 required')
        self.version = version
        found = self.command('rev-parse', '--verify', VERSION_REF + '^{commit}').decode().strip()
        if found != version or self.command('rev-list', '--all', '--count').strip() != b'1':
            raise Refusal('invalid_repo', 'exactly one frozen version required')
        if git.repos_checked.get(self.dir) != hash:
            self.command('fsck', '--full', '--strict', '--no-reflogs')
            types = self.command('cat-file', '--batch-all-objects', '--batch-check=%(objecttype)')
            if types.splitlines().count(b'commit') != 1:
                raise Refusal('invalid_repo', 'objects containing several commits')
            git.repos_checked[self.dir] = hash
        self.files = []
        total = 0
        for record in self.command('ls-tree', '-r', '-l', '-z', '--full-tree', version).split(b'\x00'):
            if not record:
                continue
            meta, path = record.split(b'\t', 1)
            mode, type_object, sha, size = meta.decode('ascii').split()
            path = relative(path.decode('utf-8'))
            n = int(size) if size != '-' else 0
            if n < 0 or not SHA40.fullmatch(sha):
                raise Refusal('invalid_repo', 'invalid object metadata')
            total += n
            if total > git.a.max_repo_bytes:
                raise Refusal('too_big', 'decompressed content exceeds the cap')
            self.files.append({'path': path, 'mode': mode, 'type': type_object, 'sha': sha, 'bytes': n})
        self.by_path = {f['path']: f for f in self.files}
        self.blobs = {}
    def command(self, *args, cap=None, input=None):
        return self.git.run(args, self.dir, cap=cap, input=input)
    def _blob_file(self, path):
        relative(path)
        f = self.by_path.get(path)
        if f is None or f['type'] != 'blob':
            raise Refusal('missing_path', 'file absent from the frozen version')
        return f
    def load_blobs(self, paths):
        'Preload unique SHAs in bounded batches, in request order.'
        expected = {}
        for path in paths:
            f = self._blob_file(path)
            sha, n = f['sha'], f['bytes']
            if ((sha in self.blobs and len(self.blobs[sha]) != n) or (sha in expected and expected[sha] != n)):
                raise Refusal('invalid_repo', 'inconsistent blob size')
            if sha not in self.blobs:
                expected[sha] = n
        batch, cap = [], 0
        for sha, n in expected.items():
            header = f'{sha} blob {n}\n'.encode('ascii')
            size = len(header) + n + 1
            if size > MAX_BLOB_BATCH_BYTES or len(sha) + 1 > MAX_GIT_INPUT_BYTES:
                raise Refusal('too_big', 'blob exceeds the batch cap')
            if batch and (cap + size > MAX_BLOB_BATCH_BYTES or (len(batch) + 1) * 41 > MAX_GIT_INPUT_BYTES):
                self._read_batch(batch, cap)
                batch, cap = [], 0
            batch.append((sha, n, header))
            cap += size
        if batch:
            self._read_batch(batch, cap)
    def _read_batch(self, batch, cap):
        input = ''.join(sha + '\n' for sha, _, _ in batch).encode('ascii')
        data, position, blobs = self.command('cat-file', '--batch', input=input, cap=cap), 0, {}
        for sha, n, header in batch:
            if not data.startswith(header, position):
                raise Refusal('invalid_repo', 'inconsistent blob header')
            start = position + len(header)
            end = start + n
            if len(data) < end + 1 or data[end:end+1] != b'\n':
                raise Refusal('invalid_repo', 'inconsistent blob size')
            blobs[sha] = data[start:end]
            position = end + 1
        if position != len(data):
            raise Refusal('invalid_repo', 'extra data after the blobs')
        self.blobs.update(blobs)
    def blob(self, path):
        f = self._blob_file(path)
        self.load_blobs([path])
        return self.blobs[f['sha']]
if __name__ == '__main__':
    import argparse
    Parser(description=__doc__).parse_args()
