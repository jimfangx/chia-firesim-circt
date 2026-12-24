import sys,csv,shutil,zipfile,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from generate import *
import audit_history as ah
from audit_history import key,input_pair
G=OUT/'gap-tests-20261218'
N=OUT/'counter-tests-20261222'
RUN=HERE/'run'
sys.path.append(str(G))
from gaps import require,FRONT,inspect_inputs,save_csv,COMPILER
GAPS=N/'coverage/remaining.csv'
with GAPS.open() as stream: gaps=list(csv.DictReader(stream))
targets={r['target'] for r in gaps}
old=read(G/'manifest.json')
clock=read(N/'manifest.json')
def origins():
    return {t:Path(old['inputs'][t]['directory']) if t in old['inputs'] else N/'run/inputs'/t if t in clock['frontends'] else G/'run/inputs'/t for t in targets}
aliases={('firechip.chip.FireSimRocketConfig','vcu118'):'firechip.chip.FireSimRocket4GiBDRAMConfig',
         ('firechip.chip.FireSimRocketMMIOOnlyConfig','vcu118'):'firechip.chip.FireSimRocketMMIOOnly4GiBDRAMConfig',
         **{('chipyard.TutorialStarterConfig',r['platform']):'chipyard.RocketConfig' for r in gaps}}
