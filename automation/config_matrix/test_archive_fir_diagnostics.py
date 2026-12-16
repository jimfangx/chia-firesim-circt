"""Recovery checks for the FIRRTL diagnostic archive, including shared files."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

import archive_fir_diagnostics as archiver


class FIRArchiveTest(unittest.TestCase):
    def test_recovery_preserves_products_inputs_failures_and_shared_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'inputs/post-source.fir'
            source.parent.mkdir()
            source.write_bytes(b'original source')
            paths = []
            products = []
            for i in range(2):
                row = root / 'rows' / str(i)
                candidate = row / 'candidate'
                candidate.mkdir(parents=True)
                product = candidate / 'post-final.fir'
                product.write_bytes(b'final product')
                products.append(product)
                (row / 'result.json').write_text(json.dumps({
                    'status': 'compiled',
                    'products': {product.name: archiver.digest(product)},
                }))
                paths.append(candidate / 'post-intermediate.fir')
            paths[0].write_bytes(b'circuit Original :\n' * 10000)
            os.link(paths[0], paths[1])
            os.chmod(paths[0], 0o640)
            os.utime(paths[0], ns=(1234567890000000000,1234567891000000000))
            incomplete = root / 'rows/incomplete/candidate'
            incomplete.mkdir(parents=True)
            untouched = incomplete / 'post-partial.fir'
            untouched.write_bytes(b'in progress')
            failed = root / 'rows/failed/candidate'
            failed.mkdir(parents=True)
            (failed.parent / 'result.json').write_text(json.dumps({
                'status': 'compile_failed', 'products': {},
            }))
            failure = failed / 'post-failure.fir'
            failure.write_bytes(b'failure evidence')
            # An unselected hardlink prevents archival of its whole group.
            external = root / 'outside.fir'
            external.write_bytes(b'shared with unselected path')
            linked = paths[0].parent / 'post-external.fir'
            os.link(external, linked)
            journal = root / 'journal.jsonl'
            with contextlib.redirect_stdout(io.StringIO()):
                result = archiver.archive([root], journal, 1)
            self.assertEqual((result['groups'],result['files']), (1,2))
            records = [json.loads(line) for line in journal.read_text().splitlines()]
            rows = {r['path']:r for r in records if 'path' in r}
            for path in paths:
                self.assertFalse(path.exists())
                self.assertTrue(path.with_name(path.name + '.gz').is_file())
            self.assertEqual(archiver.restore(journal), 2)
            for path in paths:
                row = rows[str(path)]
                info = path.stat()
                self.assertEqual(stat.S_IMODE(info.st_mode), row['mode'])
                self.assertEqual(info.st_mtime_ns, row['mtime_ns'])
                self.assertEqual(info.st_atime_ns, row['atime_ns'])
            # Reading either hardlink changes atime on their shared inode.
            for path in paths:
                row = rows[str(path)]
                self.assertEqual(archiver.digest(path), row['sha256'])
            self.assertEqual(paths[0].stat().st_ino, paths[1].stat().st_ino)
            self.assertEqual(paths[0].stat().st_nlink, 2)
            for product in products:
                self.assertEqual(product.read_bytes(), b'final product')
            self.assertEqual(source.read_bytes(), b'original source')
            self.assertEqual(untouched.read_bytes(), b'in progress')
            self.assertEqual(failure.read_bytes(), b'failure evidence')
            self.assertEqual(linked.stat().st_ino, external.stat().st_ino)
            # Recovery is idempotent, including the restored sharing.
            self.assertEqual(archiver.restore(journal), 0)


if __name__ == '__main__':
    unittest.main()
