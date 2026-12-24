from pathlib import Path
import json,resource,shutil,subprocess,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests'
soft,hard=resource.getrlimit(resource.RLIMIT_STACK);resource.setrlimit(resource.RLIMIT_STACK,(8*1024*1024,hard))
cmd=[str(root/'.conda-env/bin/ctest'),'--test-dir',str(build),'--output-on-failure','--no-tests=error','-R','^goldengate-(source-sink-wiring|lower-types-targets|global-reset-wiring|host-clock-wiring|trigger-wiring|external-dependency|comb-dependency|annotation-target-index|debug-snapshot-policy|native-chirrtl-annotations|baseline-sram-config|fame-model-selection|fame-multiple-virtual-clocks(-check)?|fame-mixed-clock-models(-check)?|fame-mixed-clock-gates-check|fame-output-selection|fame-channel-clock-domains)$']
start=time.monotonic()
with (out/'ctest.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
last=build/'Testing/Temporary/LastTest.log'
if last.exists():shutil.copyfile(last,out/'ctest-LastTest.log')
record={'command':cmd,'returncode':r.returncode,'seconds':round(time.monotonic()-start,3),'stack_limit_bytes':8*1024*1024}
(out/'ctest-result.json').write_text(json.dumps(record,indent=2)+'\n');print('Native shared source/sink/reset/clock and FAME regressions terminal',r.returncode,flush=True)
raise SystemExit(r.returncode)
