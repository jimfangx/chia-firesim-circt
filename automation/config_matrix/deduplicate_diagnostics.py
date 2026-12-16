#!/usr/bin/env python3
"""Deduplicate immutable completed matrix diagnostics; journal reversible links.

Only successful matrix rows are eligible. Their runner treats completed output
directories as immutable. Final products and inputs are excluded. Paths and
bytes stay available; a journal restores independent files and original mtimes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''): h.update(block)
    return h.hexdigest()


def regular(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode): raise ValueError('not a regular file: ' + str(path))
    return s


def deduplicate(roots, journal, minimum=65536, apply=False):
    if journal.exists(): raise ValueError('refusing to overwrite journal')
    candidates = []
    for root in roots:
        root = root.resolve()
        for receipt in sorted(root.glob('rows/*/result.json')):
            data = json.loads(receipt.read_text())
            if data.get('status') != 'compiled': continue
            candidate = receipt.parent / 'candidate'
            if candidate.is_symlink(): raise ValueError('symlink candidate')
            for path in sorted(candidate.glob('post-*.json')):
                if path.name in data['products']: continue
                if not path.resolve().is_relative_to(root): raise ValueError('escaped output root')
                info = regular(path)
                if info.st_size >= minimum: candidates.append((path, info))
    # Hash only size/mode/owner groups that can actually contain duplicates.
    groups = {}
    for path, info in candidates:
        key = (info.st_size, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid, info.st_dev)
        groups.setdefault(key, []).append((path, info))
    journal.parent.mkdir(parents=True, exist_ok=True)
    files = 0; saved = 0; hashed = 0
    with journal.open('x') as log:
        log.write(json.dumps({'format': 1, 'apply': apply, 'roots': list(map(str, roots)),
                              'policy': 'Only non-product post-*.json from compiled, immutable matrix rows.'}) + '\n')
        log.flush(); os.fsync(log.fileno())
        for group in groups.values():
            if len(group) < 2: continue
            seen = {}
            for path, prior in group:
                current = regular(path)
                if (prior.st_ino, prior.st_mtime_ns, prior.st_size) != (current.st_ino, current.st_mtime_ns, current.st_size):
                    raise ValueError('diagnostic changed while scanning: ' + str(path))
                key = digest(path); hashed += prior.st_size
                if key not in seen: seen[key] = path; continue
                source = seen[key]; source_info = regular(source)
                if (source_info.st_dev, source_info.st_ino) == (prior.st_dev, prior.st_ino): continue
                if digest(source) != key: raise ValueError('representative changed')
                record = {'path': str(path), 'representative': str(source), 'sha256': key,
                          'bytes': prior.st_size, 'mode': stat.S_IMODE(prior.st_mode),
                          'atime_ns': prior.st_atime_ns, 'mtime_ns': prior.st_mtime_ns,
                          'original_links': prior.st_nlink}
                # Commit the recovery information before atomically replacing a path.
                log.write(json.dumps(record) + '\n'); log.flush(); os.fsync(log.fileno())
                if apply:
                    fd, temporary = tempfile.mkstemp(prefix='.dedup-', dir=path.parent)
                    os.close(fd); os.unlink(temporary)
                    try:
                        os.link(source, temporary, follow_symlinks=False)
                        if digest(Path(temporary)) != key: raise ValueError('linked contents changed')
                        os.replace(temporary, path)
                    finally:
                        Path(temporary).unlink(missing_ok=True)
                files += 1
                # Removing one link frees data only when it was the last old link.
                if prior.st_nlink == 1: saved += prior.st_blocks * 512
        result = {'files': files, 'estimated_reclaimed_bytes': saved, 'hashed_bytes': hashed, 'applied': apply}
        log.write(json.dumps({'summary': result}) + '\n')
    return result


def restore(journal):
    records = [json.loads(line) for line in journal.read_text().splitlines()]
    if not records[0].get('apply'): raise ValueError('journal is a dry run')
    count = 0
    for record in records[1:]:
        if 'path' not in record: continue
        path = Path(record['path']); regular(path)
        if digest(path) != record['sha256']: raise ValueError('refusing to replace changed contents')
        fd, temporary = tempfile.mkstemp(prefix='.restore-', dir=path.parent); os.close(fd)
        try:
            shutil.copyfile(path, temporary)
            if digest(Path(temporary)) != record['sha256']: raise ValueError('restore copy mismatch')
            os.chmod(temporary, record['mode'])
            os.utime(temporary, ns=(record['atime_ns'], record['mtime_ns']))
            os.replace(temporary, path)
        finally: Path(temporary).unlink(missing_ok=True)
        count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, action='append', default=[])
    parser.add_argument('--journal', type=Path, required=True)
    parser.add_argument('--minimum', type=int, default=65536)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--restore', action='store_true')
    args = parser.parse_args()
    if args.restore: print(json.dumps({'restored': restore(args.journal)}))
    else: print(json.dumps(deduplicate(args.root, args.journal, args.minimum, args.apply)))
if __name__ == '__main__': main()
