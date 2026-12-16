import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('dedup', Path(__file__).with_name('deduplicate_diagnostics.py'))
dedup = importlib.util.module_from_spec(spec); spec.loader.exec_module(dedup)

class DedupTests(unittest.TestCase):
    def test_roundtrip_and_exclusions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); paths = []
            for i, status in enumerate(['compiled', 'compiled', 'compile_failed']):
                row = root / 'rows' / str(i); candidate = row / 'candidate'; candidate.mkdir(parents=True)
                (row / 'result.json').write_text(json.dumps({'status': status, 'products': {'post-bridge-extraction-all.json': 'recorded'}}))
                path = candidate / 'post-stage.json'; path.write_bytes(b'unchanged\n' * 100); paths.append(path)
                (candidate / 'post-bridge-extraction-all.json').write_bytes(path.read_bytes())
            before = [(p.read_bytes(), p.stat().st_mtime_ns, p.stat().st_ino) for p in paths]
            product = root / 'rows/1/candidate/post-bridge-extraction-all.json'; product_inode = product.stat().st_ino
            journal = root / 'journal.jsonl'; result = dedup.deduplicate([root], journal, 1, True)
            self.assertEqual(result['files'], 1)
            self.assertEqual(paths[0].stat().st_ino, paths[1].stat().st_ino)
            self.assertEqual(paths[2].stat().st_ino, before[2][2])
            self.assertEqual(product.stat().st_ino, product_inode)
            self.assertEqual(dedup.restore(journal), 1)
            self.assertNotEqual(paths[0].stat().st_ino, paths[1].stat().st_ino)
            for p, (data, mtime, _) in zip(paths, before):
                self.assertEqual(p.read_bytes(), data); self.assertEqual(p.stat().st_mtime_ns, mtime)
            with self.assertRaises(ValueError): dedup.deduplicate([root], journal, 1, True)

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); candidate = root / 'rows/1/candidate'; candidate.mkdir(parents=True)
            (candidate.parent / 'result.json').write_text(json.dumps({'status':'compiled','products':{}}))
            source = root / 'source'; source.write_text('data'); (candidate / 'post-link.json').symlink_to(source)
            with self.assertRaises(ValueError): dedup.deduplicate([root], root/'journal', 1, True)

if __name__ == '__main__': unittest.main()
