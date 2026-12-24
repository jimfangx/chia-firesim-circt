from pathlib import Path
import hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((out/'build-result.json').read_text());assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved'];assert all(D(p)==h for p,h in build['source_sha256'].items())
old=out.parent/'blackbox-path-resources-v2-20261122';production=json.loads((old/'build-result.json').read_text());assert production['returncode']==0 and production['inputs_unchanged'] and production['protected_preserved']
compiler=json.loads((old/'compiler.json').read_text());assert D(compiler['path'])==compiler['sha256']==D(root/'.local/goldengate-circt-tests/goldengate-circt')
ctest=json.loads((out/'ctest-result.json').read_text());assert ctest['returncode']==0 and ctest['protected_preserved']
assert D(out/'ctest.log')==ctest['log_sha256'] and D(out/'LastTest.log')==ctest['last_test_log_sha256']
assert len(re.findall(r'\d/4 Test', (out/'ctest.log').read_text()))==4
assert '100% tests passed, 0 tests failed out of 4' in (out/'ctest.log').read_text()
assert all(D(p)==h for p,h in build['protected_sha256'].items())
comparison=json.loads((out/'default-product-comparison.json').read_text());assert len(comparison['compared'])==10 and comparison['differences']==[]
proofs=[]
for name in ['gcd-hls-platforms-20261122/verification-all-platforms.json','canonical-hls-environment-20261122/verification.json']:
 p=out.parent/name;r=json.loads(p.read_text());assert r['status']=='passed' and r['compiler_sha256']==compiler['sha256'];proofs.append({'path':str(p),'sha256':D(p)})
source=root/'sims/firesim/sim/goldengate-circt'
files=['lib/Support/SimulatorRTL.cpp','include/goldengate/SimulatorRTL.h','tools/goldengate.cpp','test/Support/SimulatorRTLTest.cpp']
inputs={str(p):D(p) for p in [Path(__file__),out/'build-result.json',old/'build-result.json',old/'compiler.json',out/'ctest-result.json',out/'ctest.log',out/'LastTest.log',out/'default-product-comparison.json']+[source/f for f in files]}
record={'status':'passed','compiler':compiler,'focused_ctests_passed':4,'covered_ctests':['host-hierarchy','simulator-rtl-absolute','simulator-rtl-relative','simulator-rtl-filename'],'default_common_products_identical':10,'source_before_snapshot':str(out.parent/'blackbox-path-resources-20261122/source-before'),'whole_original_hls_target_proofs':proofs,'input_sha256':inputs,'scope':'Reattach original BlackBoxPathAnno sources, including multiple files per external module, before native hierarchy inlining and RTL emission. Resolve input-relative paths and reject missing sources, unresolved targets and filename/content conflicts before publication. Standard CIRCT terminal LF formatting recorded explicitly. Complete old/new native HLS F2 RTL, all headers and constraint/memory-origin products remain byte-identical; added required HLS source collateral closes the prior resource gap. Other affected target epochs and full matrix remain separate.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Blackbox path source fix verified:4CTest,10identical native products,10platform HLS and fresh canonical frontend',flush=True)
