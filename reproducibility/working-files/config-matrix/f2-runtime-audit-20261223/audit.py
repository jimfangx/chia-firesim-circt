from pathlib import Path
import csv, json, re, hashlib, collections
D=Path(__file__).resolve().parent
inventory=Path('/scratch/jfx/fsim-circt/.local/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/coverage.csv')
archive=Path('/scratch/jfx/fpga-loop-audit-20261115')
def rows(path):
    with path.open() as f:return list(csv.DictReader(f))
def save(name,data):
    with (D/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
targets={r['target'] for r in rows(inventory) if r['f2']=='pass'}
assert len(targets)==224
ready={id for b in rows(archive/'builds.csv') if b['afi_ready']=='True' for id in json.loads(b['agfis'])}
runs=[]
for event in rows(archive/'runs.csv'):
    if event['manager_success']!='True' or event['metasimulation']!='False' or not int(event['sim_launch_commands']):continue
    for log in json.loads(event['uart_paths']):
        path=Path(log)
        hw=path.with_name('HW_CFG_SUMMARY').read_text()
        quint=re.search(r'^DeployQuintuplet: (f2-firesim-FireSim-.*)$',hw,re.M)
        if not quint:continue
        design=quint[1].split('FireSim-',1)[1].split('-')[0].split('_')[-1]
        target=design if '.' in design else 'firechip.chip.'+design
        assert target in targets,target
        agfi=re.search(r'^AGFI: (agfi-[0-9a-f]+)',hw,re.M)[1]
        text=path.read_text(errors='replace')
        order=['Booting Linux','CIRCT_LINUX_BOOT: PASS','CIRCT_LINUX_POWEROFF: REQUESTED','reboot: Power down','*** PASSED ***','COMMAND_EXIT_CODE="0"']
        pos=[text.find(k) for k in order]
        if min(pos)<0 or sorted(pos)!=pos or any(k in text for k in ['Kernel panic','CIRCT_LINUX_BOOT: FAIL','*** FAILED ***','CIRCT_LINUX_POWEROFF: FAIL']):continue
        cycles=int(re.search(r'Target Cycles Emulated: (\d+)',text)[1])
        assert cycles>0
        runs.append(dict(target=target,timestamp=event['start'],agfi=agfi,build_record=agfi in ready,cycles=cycles,recipe=quint[1],uartlog=log,uart_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),manager_log=event['log']))
runs.sort(key=lambda x:x['timestamp'])
save('linux-passes.csv',runs)
print('Linux passes',len(runs),'matched image build logs',sum(r['build_record'] for r in runs))
report=[]
for t in sorted(targets):
    matches=[r for r in runs if r['target']==t]
    last=matches[-1] if matches else {}
    report.append(dict(target=t,f2_transform='pass',archived_linux_passes=len(matches),latest_archived_pass=last.get('timestamp'),latest_archived_agfi=last.get('agfi'),current_f2_execution='untested'))
    if matches:print(t,len(matches),last['timestamp'],last['cycles'])
save('f2-runtime.csv',report)
