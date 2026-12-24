import sys,csv,shutil,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from generate import *
import audit_history as ah
from audit_history import key,input_pair
G=OUT/'gap-tests-20261218'
RUN=HERE/'run'
compiler=OUT/'goldengate-circt'
front=read(G/'manifest.json')['frontends']
probes={t:v for t,v in front.items() if t.split('.')[-1] in ['ChipLikeRocketConfig','TetheredChipLikeRocketConfig','VerilatorCITetheredChipLikeRocketConfig','VexiiRiscvConfig']}
def sources():
    inputs={}
    for x in lines(G/'run/ledger.jsonl'):
        if x.get('status')=='audited':
            t=x['case']['target']
            if 'Cloned64' not in t:inputs[t]=Path(x['compiler']['command'][1]).parent
    for f in (LOCAL/BASELINES/'inputs').glob('*/result.json'):
        t=read(f)['target']
        if t.split('.')[-1] in ['MultiSimSymmetricChipletRocketConfig','MultiSimMultiLinkSymmetricChipletRocketConfig','MultiSimLLCChipletRocketConfig']:inputs[t]=f.parent
    return inputs
