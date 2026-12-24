from pathlib import Path
import subprocess,sys,time
work=Path('.local/config-matrix/fased-multi-control')
while not (work/'native-results.json').exists():time.sleep(3)
for script,log in [('verify-native.py','native-verification.log'),('verify-production.py','production-verification.log')]:
 with (work/log).open('w') as f:r=subprocess.run([sys.executable,str(work/script)],stdout=f,stderr=subprocess.STDOUT)
 if r.returncode:print(script,'failed; see',log,flush=True);sys.exit(r.returncode)
 print(script,'passed',flush=True)
while not (work/'decoder-rtl-verification.json').exists():time.sleep(3)
with (work/'verification.log').open('w') as f:r=subprocess.run([sys.executable,str(work/'aggregate-verification.py')],stdout=f,stderr=subprocess.STDOUT)
print('aggregate',r.returncode,flush=True);sys.exit(r.returncode)
