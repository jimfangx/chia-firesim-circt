from pathlib import Path
from collections import Counter
import json
import subprocess
import sys

ROOT=Path('/scratch/jfx/fsim-circt')
work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'))
import matrix

compiler=json.loads((work/'compiler.json').read_text())
assert matrix.digest(compiler['path'])==compiler['sha256']
selected=[]
for root in ['latest-hardware-baseline-20261120','vitis-groundtest-features-20261120']:
    for receipt in (ROOT/'.local/config-matrix'/root).glob('rows/*/result.json'):
        row=json.loads(receipt.read_text())
        if row['status']!='compiled':continue
        if root=='latest-hardware-baseline-20261120' and row['target']=='chipyard.RocketConfig' and row['platform']in['u250','vitis']:
            selected.append((receipt,row))
        if root=='vitis-groundtest-features-20261120' and row['settings']['counter']=='WithAutoCounterPrintf':
            selected.append((receipt,row))
assert len(selected)==3
wave = sys.argv[1] if len(sys.argv) > 1 else ''
prefix = wave + '-' if wave else ''
records=[]
for index,(receipt,row)in enumerate(selected):
    command=row['command'].copy();command[0]=compiler['path'];directory=work/(prefix+'regression-'+str(index))
    command[command.index('--output-dir')+1]=str(directory)
    with(work/(prefix+'regression-'+str(index)+'.log')).open('w')as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    print('Legacy production regression',row['target'],row['platform'],result.returncode,flush=True)
    assert result.returncode==0
    products,error=matrix.complete_files(directory,row['platform']);assert not error,error
    assert products.keys()==row['products'].keys()
    groups={}
    old_dir=receipt.parent/'candidate'
    for name,h in row['products'].items():
        assert matrix.digest(old_dir/name)==h
        if products[name]==h:groups[name]='identical';continue
        assert name.endswith(('.f','.json')),name
        old=(old_dir/name).read_text().replace(str(old_dir),'<OUTPUT>')
        new=(directory/name).read_text().replace(str(directory),'<OUTPUT>')
        assert old==new,name
        groups[name]='output_path_only'
    records.append({'target':row['target'],'platform':row['platform'],'reference_receipt':str(receipt),
                    'command':command,'products':products,'classifications':groups})
    matrix.write_json(work/(prefix+'regressions.json'),{'passed':True,'compiler_sha256':compiler['sha256'],'cases':records})
assert matrix.digest(compiler['path'])==compiler['sha256']
print('Production regression totals',dict(Counter(g for r in records for g in r['classifications'].values())),flush=True)
