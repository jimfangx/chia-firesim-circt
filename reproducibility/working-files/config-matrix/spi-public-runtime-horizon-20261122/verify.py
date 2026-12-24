from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
build=load(out/'verification.json');assert build['status']=='passed' and build['all_invocations_finished'];assert all(x['returncode']==0 for x in build['steps'])
for f,h in build['input_sha256'].items():assert D(f)==h,f
for f,h in build['backend_products'].items():assert D(f)==h,f
for f in (out/'runtime').iterdir():
 canonical=root/'automation/config_matrix/reference/spi_flash'/f.name
 if canonical.exists():assert D(f)==D(canonical),str(f)
reg=root/'.local/config-matrix/spi-horizon-20261122';recovery=root/'.local/config-matrix/spi-horizon-controller-recovery-20261122/verification.json'
for f in [reg/'followups-v2.json',reg/'zero-result.json',recovery]:
 d=load(f);assert d['status']=='passed'
 for path,h in d['input_sha256'].items():assert D(path)==h,path
 if f.name=='followups-v2.json':
  for key in ['all_test_input_sha256','reused_object_sha256','log_sha256']:
   for path,h in d[key].items():assert D(path)==h,path
 if f==recovery:assert len(d['cases'])==3 and all(len(c['runs'])==3 for c in d['cases'])
binary=build['f2_driver'];assert D(binary['path'])==binary['sha256'] and not binary['executed']
r=subprocess.run(['readelf','-h',binary['path']],text=True,capture_output=True);assert r.returncode==0 and 'ELF64' in r.stdout and 'Advanced Micro Devices X86-64' in r.stdout
(out/'readelf.log').write_text(r.stdout+r.stderr)
record={'status':'passed','build_receipt_sha256':D(out/'verification.json'),'verification_script_sha256':D(__file__),'f2_driver':binary,'ELF64':True,'readelf_returncode':r.returncode,'source_receipts':{str(f):D(f) for f in [reg/'followups-v2.json',reg/'zero-result.json',recovery]},'fpga_opened':False,'scope':'Current paused-pin settle runtime built through reusable public frontend metadata, actual native F2 constructor header, isolated SDK and exact original source backend. Actual generic run loop passes final/profile/stop/abort and zero-cycle tests over real native FAME/PeekPoke. Current headers separately pass all9original controller/clock-ratio/fault cases. F2 ELF linked and inspected, never executed; no FPGA or whole-Rocket software claim.','full_matrix_complete':False}
(out/'independent-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Current paused-horizon runtime F2 build independently verified')
