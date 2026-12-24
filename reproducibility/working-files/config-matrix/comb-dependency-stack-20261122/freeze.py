from pathlib import Path
import hashlib,json,shutil
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
def digest(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
build=json.loads((out/'build-result.json').read_text())
assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
assert all(digest(p)==h for p,h in build['source_sha256'].items())
exe=root/'.local/goldengate-circt-tests/goldengate-circt';sha=digest(exe);frozen=out/('goldengate-circt-'+sha)
assert not frozen.exists();shutil.copyfile(exe,frozen);frozen.chmod(0o555);assert digest(frozen)==sha
record={'path':str(frozen),'sha256':sha,'source_build_receipt':str(out/'build-result.json'),'source_build_receipt_sha256':digest(out/'build-result.json'),'scope':'Expression dependency traversal uses an explicit ordered worklist instead of native recursion. Assertions and source targets are unchanged. Frozen binary is distinct from historical7455 compiler.','full_matrix_complete':False}
(out/'compiler.json').write_text(json.dumps(record,indent=2)+'\n');print('Frozen iterative-dependency compiler',sha,flush=True)
