from pathlib import Path
import copy,json,math,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
parent=root/'.local/config-matrix/additional-unit-inventory-20261122/inventory.json';base=json.loads(parent.read_text());verify_sources(base)
record=copy.deepcopy(base);references=root/'.local/config-matrix/additional-unit-fidelity-20261122';fixed=root/'.local/config-matrix/testchip-original-workload-20261122';frozen={}
files=[Path(__file__),root/'automation/config_matrix/freeze_testchip_tables.py',root/'automation/config_matrix/unit_library_run.py']
for t in record['targets']:
 if t['name'] not in ['testchipip.test.TestChipUnitTestConfig','testchipip.test.WithTestChipUnitTests']:continue
 short=t['name'].rsplit('.',1)[-1];receipt=fixed/(short+'.json');proof=json.loads(receipt.read_text());assert proof['status']=='passed' and proof['original_workload_table_entries_preserved']==256 and proof['identical_original_harness_definitions']==3733
 assert all(matrix.digest(p)==h for p,h in proof['input_sha256'].items()) and matrix.digest(proof['output'])==proof['output_sha256']
 original=references/(short+'-original')/'FireSim.fir'
 t.update(original_workload_fir=str(original),original_workload_fir_sha256=matrix.digest(original),original_workload_receipt={'path':str(receipt),'sha256':matrix.digest(receipt)},source_workload_preservation='Use all four32-entry traffic tables from both original TLCTCTester modules,256total source entries. Preserve every other target statement and require complete original source fidelity. No target class or stochastic test algorithm changed.')
 frozen[t['name']]={'original_fir':str(original),'preserved_adapted_fir':proof['output'],'receipt':str(receipt)}
 files.extend([original,Path(proof['output']),receipt])
assert len(frozen)==2
for p in files:record['sources'][str(p.relative_to(root))]=matrix.digest(p)
record.update(original_workload_parent_inventory={'path':str(parent),'sha256':matrix.digest(parent)},source_workload_freezes=frozen,unit_library_workload_runner_sha256=matrix.digest(root/'automation/config_matrix/unit_library_run.py'),original_workload_inventory_tool_sha256=matrix.digest(__file__))
record['scope']+=' Original TestChip elaboration-time random traffic tables are pinned as source inputs and preserved by unit_library_run.py before input hashing. Independent random draws are not ignored in fidelity checks.'
verify_sources(record);matrix.write_json(out/'inventory.json',record);print('Pinned original TestChip workloads for2targets; all12additional target declarations retained',flush=True)
