from pathlib import Path
import json,subprocess,time
w=Path('.local/config-matrix/multi-fased-xbar')
while not (w/'build-status.json').exists():time.sleep(2)
assert json.loads((w/'build-status.json').read_text())['returncode']==0
cmd=['.conda-env/bin/ctest','--test-dir','.local/goldengate-circt-tests','-R','^goldengate-(fased-multi-host|fpga-top-shell|host-memory-crossbar-attachment|cpu-stream-port)$','--no-tests=error','--output-on-failure']
with (w/'focused-ctest.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
(w/'focused-ctest-status.json').write_text(json.dumps({'returncode':r.returncode,'command':cmd},indent=2)+'\n');raise SystemExit(r.returncode)
