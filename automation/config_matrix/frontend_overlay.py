#!/usr/bin/env python3
"""Create an immutable frontend JAR from an assembly and isolated Scala classes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile


def overlay(base, classes, output, receipt):
    base, classes, output = base.resolve(), classes.resolve(), output.resolve()
    if output.exists():
        raise ValueError('Refusing to replace a frontend artifact: ' + str(output))
    replacements = {p.relative_to(classes).as_posix(): p.read_bytes()
                    for p in classes.rglob('*.class')}
    if not replacements:
        raise ValueError('No isolated classes were supplied')
    roots = {name.split('$')[0].removesuffix('.class') for name in replacements}
    replaced = lambda name: any(name == root + '.class' or name.startswith(root + '$')
                                for root in roots)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=output.parent, suffix='.jar.tmp')
    os.close(fd)
    temporary = Path(temporary)
    removed, unchanged = [], 0
    try:
        with zipfile.ZipFile(base) as original, zipfile.ZipFile(temporary, 'w') as result:
            names = set(original.namelist())
            if any(name.startswith('META-INF/') and name.endswith(('.SF', '.RSA', '.DSA'))
                   for name in names):
                raise ValueError('Cannot overlay a signed assembly')
            for info in original.infolist():
                name = info.filename
                if replaced(name):
                    if name in replacements:
                        result.writestr(info, replacements[name])
                    else:
                        removed.append(name)
                else:
                    result.writestr(info, original.read(name))
                    unchanged += 1
            for name, data in replacements.items():
                if name not in names:
                    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    result.writestr(info, data)
        with zipfile.ZipFile(base) as original, zipfile.ZipFile(temporary) as result:
            for name in original.namelist():
                if not replaced(name):
                    assert original.read(name) == result.read(name), name
            for name, data in replacements.items():
                assert result.read(name) == data, name
        # Publish without replacing a JAR another run may already have pinned.
        os.link(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    sha = lambda data: hashlib.sha256(data).hexdigest()
    data = {'base': str(base), 'base_sha256': sha(base.read_bytes()),
            'frontend': str(output), 'frontend_sha256': sha(output.read_bytes()),
            'unchanged_entries_verified': unchanged, 'removed_obsolete_entries': removed,
            'class_sha256': {name: sha(value) for name, value in replacements.items()}}
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(data, indent=2) + '\n')
    print('Frontend overlay:', len(replacements), 'classes;', unchanged, 'entries unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--classes', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    overlay(args.base, args.classes, args.output, args.receipt)
