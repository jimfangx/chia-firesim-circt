#!/usr/bin/env python3
"""Losslessly archive intermediate FIRRTL from completed successful matrix rows.

Uses the JSON diagnostic archiver's checked compression and recovery format.
Source inputs, receipt products and incomplete rows are never selected.
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import stat

from archive_diagnostics import digest, prepare, restore


def archive(roots, journal, minimum):
    assert not journal.exists()
    groups = {}
    seen = set()
    for root in roots:
        root = root.resolve()
        for receipt in sorted(root.glob('rows/*/result.json')):
            data = json.loads(receipt.read_text())
            if data.get('status') != 'compiled':
                continue
            candidate = receipt.parent / 'candidate'
            assert not candidate.is_symlink()
            for path in sorted(candidate.glob('post-*.fir')):
                if path in seen or path.name in data['products']:
                    continue
                seen.add(path)
                info = path.lstat()
                assert stat.S_ISREG(info.st_mode) and not path.is_symlink()
                assert path.resolve().is_relative_to(root)
                if info.st_size >= minimum and not path.with_name(path.name + '.gz').exists():
                    groups.setdefault((info.st_dev, info.st_ino), []).append((path, info))
    # Keep every member of each hardlink group recoverable together.
    eligible = [g for g in groups.values() if len(g) == g[0][1].st_nlink]
    files = saved = group_count = 0
    with journal.open('x') as log, concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        log.write(json.dumps({'format': 1, 'roots': list(map(str, roots)),
                              'policy': 'Only non-product post-*.fir in compiled rows; verified decompression before removal; complete hardlink groups and recovery metadata retained.'}) + '\n')
        log.flush()
        os.fsync(log.fileno())
        for offset in range(0, len(eligible), 2):
            for temporary, rows, blocks in pool.map(prepare, eligible[offset:offset + 2]):
                try:
                    first = Path(rows[0]['archive'])
                    os.replace(temporary, first)
                    for row in rows[1:]:
                        os.link(first, Path(row['archive']))
                    for row in rows:
                        log.write(json.dumps(row) + '\n')
                    log.flush()
                    os.fsync(log.fileno())
                    for row in rows:
                        path = Path(row['path'])
                        assert digest(path) == row['sha256']
                        path.unlink()
                    files += len(rows)
                    group_count += 1
                    saved += blocks - first.stat().st_blocks * 512
                    if group_count % 100 == 0:
                        print(json.dumps({'groups': group_count, 'files': files,
                                          'estimated_reclaimed_bytes': saved}), flush=True)
                finally:
                    temporary.unlink(missing_ok=True)
        result = {'groups': group_count, 'files': files, 'estimated_reclaimed_bytes': saved}
        log.write(json.dumps({'summary': result}) + '\n')
        print(json.dumps(result), flush=True)
    return result


def main():
    if not __debug__:
        raise SystemExit('Archive verification requires Python assertions enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, action='append', default=[])
    parser.add_argument('--journal', type=Path, required=True)
    parser.add_argument('--minimum', type=int, default=1048576)
    parser.add_argument('--restore', action='store_true')
    args = parser.parse_args()
    if args.restore:
        print(json.dumps({'restored': restore(args.journal)}))
    else:
        archive(args.root, args.journal, args.minimum)


if __name__ == '__main__':
    main()
