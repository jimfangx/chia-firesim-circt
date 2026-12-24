from pathlib import Path
import json,hashlib,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';base=root/'.local/config-matrix';load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=load(out/'compiler.json');assert D(compiler['path'])==compiler['sha256'];old=load(base/'ara-native-support-20261123/focused-verification.json');assert old['status']=='passed_Ara_catalog_and_conservative_source_dependency_regressions'
comb=build/'goldengate-comb-dependency-test';assert D(comb)==old['input_sha256'][str(comb)]
controls=build/'verilator-source-dependencies/verification.json';c=load(controls);assert c['status']=='passed_actual_Verilator_AST_dependency_clock_state_and_negative_controls' and c['clock_gate_four_state_checks']==64 and all(D(p)==h for p,h in c['input_sha256'].items())
last=build/'Testing/Temporary/LastTest.log';shutil.copyfile(last,out/'LastTest.before-final-source-contract.log');cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'-R','^goldengate-external-dependency$','--output-on-failure','--no-tests=error','-j','1']
with (out/'ctest.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
shutil.copyfile(last,out/'LastTest.focused.log');assert r.returncode==0
pins={str(p):D(p) for p in [Path(__file__),out/'compiler.json',out/'ctest.log',out/'LastTest.focused.log',controls,comb,build/'goldengate-external-dependency-test',base/'ara-native-support-20261123/focused-verification.json']}
record=dict(status='passed_Ara_catalog_and_conservative_source_dependency_regressions',compiler_sha256=compiler['sha256'],input_sha256=pins,fresh_CTest='goldengate-external-dependency',reused_byte_identical_comb_dependency_binary=True,source_AST_actual_SV_cases=15,four_state_clock_gate_checks=64,scope='Rebuilt source-bound contract installer regression passed. Existing combinational dependency test binary and conservative AST helper/control inputs are byte-identical to the prior passing15actual SV/64four-state checks. Actual target/SDK/RTL/runtime/platform-option validation remains separate.',full_matrix_complete=False)
(out/'focused-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],compiler['sha256'],flush=True)
