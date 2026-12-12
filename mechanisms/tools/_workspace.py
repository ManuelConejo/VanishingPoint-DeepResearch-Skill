# SPDX-License-Identifier: Apache-2.0
"""Confined, no-follow workspace IO shared by the mechanism tools (POSIX)."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import time
try:
    import fcntl
except ImportError:
    fcntl = None


class Refusal(ValueError):
    """Secret-free tool diagnostic."""


def require_posix():
    if (os.name != 'posix' or not hasattr(os, 'O_DIRECTORY')
            or not hasattr(os, 'O_NOFOLLOW') or os.open not in os.supports_dir_fd):
        raise Refusal('mechanism tools require a POSIX system with no-follow directory IO')


@contextmanager
def file_guard(fs, path, wait=10, label='access guard'):
    if fcntl is None:
        raise Refusal('POSIX flock required on this system')
    with fs.open(path, 'ab') as stream:
        deadline = time.monotonic() + wait
        while True:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise Refusal(label + ' wait timed out; no effect, retry later') from None
                time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def safe(path):
    path = Path(path)
    if '..' in path.parts:
        raise Refusal('parent traversal forbidden')
    if path.is_symlink():
        raise Refusal('linked paths forbidden')
    return path


class Workspace:
    def __init__(self, root):
        require_posix()
        root = safe(root).absolute()
        # System aliases above the explicit workspace are allowed. Within it,
        # every component is opened relative to directory descriptors, no follow.
        self.given = root
        self.root = root.parent.resolve() / root.name

    def relative(self, path):
        path = safe(path).absolute()
        for root in (self.given, self.root):
            try:
                return path.relative_to(root)
            except ValueError:
                pass
        raise Refusal('path outside workspace forbidden')

    @contextmanager
    def parent(self, path, create=False):
        relative = self.relative(path)
        if create:
            # Create each missing level privately, anchored at directory descriptors.
            fd = os.open(self.root.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                for name in self.root.parts[1:]:
                    try:
                        os.mkdir(name, 0o700, dir_fd=fd)
                    except FileExistsError:
                        pass
                    child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    os.close(fd)
                    fd = child
            except BaseException:
                os.close(fd)
                raise
        else:
            fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for name in relative.parts[:-1]:
                if create:
                    try:
                        os.mkdir(name, 0o700, dir_fd=fd)
                    except FileExistsError:
                        pass
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = child
            yield fd, relative.name
        finally:
            os.close(fd)

    def mkdir(self, path):
        with self.parent(path, create=True) as (fd, name):
            os.mkdir(name, 0o700, dir_fd=fd)

    @contextmanager
    def open(self, path, mode='rb'):
        flags = {'rb': os.O_RDONLY, 'xb': os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                 'ab': os.O_RDWR | os.O_CREAT | os.O_APPEND}[mode]
        with self.parent(path, create=mode != 'rb') as (parent, name):
            fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise Refusal('non-regular or hard-linked file forbidden')
            if mode != 'rb':
                os.fchmod(fd, 0o600)
            stream = os.fdopen(fd, mode)
            fd = None
            with stream:
                yield stream
        finally:
            if fd is not None:
                os.close(fd)

    def read(self, path):
        with self.open(path) as stream:
            return stream.read()

    def write(self, path, data, replace=False):
        if isinstance(data, str):
            data = data.encode('utf-8')
        path = safe(path)
        if replace:
            # Refuse even a destination link; replacing it would conceal abuse.
            with self.parent(path, create=True) as (fd, name):
                try:
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        raise Refusal('linked or non-regular file forbidden')
                except FileNotFoundError:
                    pass
            temp = path.with_name(path.name + '.new')
        else:
            temp = path
        with self.open(temp, 'xb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            with self.parent(path) as (fd, name):
                os.replace(temp.name, name, src_dir_fd=fd, dst_dir_fd=fd)

    def json(self, path):
        return json.loads(self.read(path))

    def save(self, path, value, replace=False):
        self.write(path, json.dumps(value, indent=2, allow_nan=False) + '\n', replace)
