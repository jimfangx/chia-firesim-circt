from pathlib import Path
import collections,hashlib,itertools,json,sys
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));import memory_activation
out=Path(__file__).resolve().parent;base=root/'.local/config-matrix';source=base/'spi-cs-observer-20261122';load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
parentpath=base/'spi-all540-final-audit-20261122/verification.json';parent=load(parentpath);assert parent['verified_rows']==540
pins={str(p):D(p) for p in [Path(__file__),Path(memory_activation.__file__),parentpath]};rows=[];seen=set();counts=collections.Counter();controls=[]
for entry in parent['rows']:
 p=source/'rows'/entry['row_id']/'result.json';row=load(p);assert D(p)==entry['native_receipt_sha256'];candidate=p.parent/'candidate'
 for name in ['FireSim-generated.sv','FireSim-generated.const.h']:assert D(candidate/name)==row['products'][name]
 memory=row['settings']['memory'];applicable='ManyPeripherals' not in row['target'];a=memory_activation.audit(candidate,memory,applicable);pins.update(a['input_sha256']);pins[str(p)]=D(p)
 key=(row['target'],row['platform'],memory,row['settings']['counter'],row['settings']['asserts']);assert key not in seen;seen.add(key)
 rows.append(dict(row_id=row['row_id'],target=row['target'],platform=row['platform'],settings=row['settings'],architecture=a));counts['applicable' if applicable else 'not_applicable']+=1
 if applicable and memory in ['FCFS16GBQuadRank','FRFCFS16GBQuadRankBankedLLC4MB'] and not controls:
  pass
 if applicable and memory=='FCFS16GBQuadRank' and not controls:
  rtl=(candidate/'FireSim-generated.sv').read_text();header=(candidate/'FireSim-generated.const.h').read_text()
  # Keep a matching unused definition: break its actual instance edge.
  mutants=[('dead_expected_scheduler',rtl.replace('GGFASEDFCFSCommandScheduler commands (','UnresolvedScheduler commands ('),header,memory),('wrong_requested_scheduler',rtl,header,'FRFCFS16GBQuadRank'),('missing_driver_constructor',rtl,header.replace('new FASEDMemoryTimingModel(','new WrongMemoryModel('),memory)]
  for name,s,h,m in mutants:
   assert s!=rtl or h!=header or m!=memory
   try:memory_activation.architecture(s,h,m)
   except AssertionError:controls.append(dict(name=name,rejected=True))
   else:raise AssertionError(name+' was accepted')
 if len(rows)%30==0:print(len(rows),'architecture cells passed',flush=True)
assert len(rows)==540 and counts=={'applicable':360,'not_applicable':180} and len(controls)==3
expected=set(itertools.product({e['target'] for e in rows},['f2','vitis'],memory_activation.MEMORIES,['','WithAutoCounter','WithAutoCounterPrintf'],['','WithSynthAsserts']));assert seen==expected
assert all(D(p)==h for p,h in pins.items())
record=dict(status='passed_540_actual_SPI_memory_architecture_cells_and_negative_controls',verified_cells=len(rows),counts=dict(counts),controls=controls,input_sha256=pins,rows=rows,scope='Independent generated FPGATop-reachable FASED scheduler/latency/LLC bank structure and SDK register map checks across all15 memory selections.180 original ManyPeripherals cells explicitly have no memory model;360 original SPI flash cells exercise actual FASED. No dynamic timing/capacity proof, latest compiler replay, runtime or wholematrix claim.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
