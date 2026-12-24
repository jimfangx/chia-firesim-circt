from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
base=out.parent
evaluation=base/'constellation-eval-audit-20261122/audit.json';debug=base/'hardware-eligibility-inventory-20261120/audit.json';spi=base/'spi-flash-originals-20261122/verification.json'
a,b,c=[json.loads(p.read_text()) for p in [evaluation,debug,spi]]
assert len(a['excluded_targets'])==9 and len(b['excluded_targets'])==5 and len(c['targets'])==3
records=[]
for source,targets,role in [(evaluation,a['excluded_targets'],'Original NoC evaluation traffic/check implementation'),(debug,b['excluded_targets'],'Original software debug-ROB trace implementation')]:
 for target in targets:records.append({'target':target,'source_audit':str(source),'direct_fpga_placement':'source-proven nonsynthesizable original DPI implementation','full_adaptation_scope':'pending_source_equivalent_host_bridge_assessment','required_invariants':'Original C++ state, workload, checks, target-cycle ordering and interfaces must be retained. No disabling DebugROB, replacing traffic, removing checks or inventing constant outputs.','role':role,'native_pass_claimed':False})
for row in c['targets']:
 assert row['file_memory_model_is_outside_chiptop'] and row['original_hardware_spi_controller_present']
 records.append({'target':row['target'],'source_audit':str(spi),'direct_fpga_placement':'Original external file-memory model uses DPI; controller hardware preserved','full_adaptation_scope':'pending_source_equivalent_spi_bridge_and_digital_pads','required_invariants':'Keep controller, original SPI protocol including rising/falling edges, required source image, capacity/read-only/write/reset behavior and all other peripherals.','role':'Source-proven harness environment outside ChipTop','native_pass_claimed':False})
assert len(records)==len({r['target'] for r in records})==17
pins={str(p):matrix.digest(p) for p in [Path(__file__),evaluation,debug,spi,root/'automation/config_matrix/ELIGIBILITY.md']}
result={'status':'adaptation_backlog_preserved','pending_source_host_assessments':records,'input_sha256':pins,'scope':'Direct-placement source exclusions remain historical evidence and are not native passes. The broader authorized FireSim task includes adding faithful host bridges; nonsynthesizable DPI code alone does not prove that such an adaptation is impossible or that a target is tapeout-only. All17configurations remain in this explicit adaptation backlog pending assessment/implementation; no successful support or eligibility decision is invented. Original inventories and receipts unchanged.','full_matrix_complete':False}
matrix.write_json(out/'verification.json',result);print('17source host-backed configurations retained in broader adaptation backlog; no native passes or exclusions invented',flush=True)
