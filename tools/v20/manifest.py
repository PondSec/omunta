#!/usr/bin/env python3
"""Write a source release manifest or verify an extracted clean release."""
import argparse
import hashlib
import subprocess
from pathlib import Path

NAME = 'SHA256SUMS'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def line(root, name):
    path = root / name
    if path.is_symlink() or not path.is_file() or '\n' in name or '\\' in name:
        raise ValueError(f'not a regular release file: {name}')
    return f'{digest(path)}  {name}\n'


def write(root):
    result = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=root)
    files = sorted(set(result.decode().strip('\0').split('\0')) - {NAME, ''})
    data = ''.join(line(root, name) for name in files)
    (root / NAME).write_text(data)
    return len(files)


def verify(root):
    files = sorted(p.relative_to(root).as_posix() for p in root.rglob('*')
                   if (p.is_file() or p.is_symlink()) and p != root / NAME)
    data = ''.join(line(root, name) for name in files)
    if (root / NAME).read_text() != data:
        raise ValueError('release manifest differs in content or membership')
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['write', 'verify'])
    parser.add_argument('directory', type=Path, default=Path.cwd(), nargs='?')
    args = parser.parse_args()
    count = {'write': write, 'verify': verify}[args.action](args.directory.resolve())
    print(f'{args.action}: {count} source files')


if __name__ == '__main__':
    main()
