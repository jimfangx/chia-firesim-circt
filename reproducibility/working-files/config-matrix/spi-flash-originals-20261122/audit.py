from pathlib import Path
import json,re,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import collect,reachable
parent=out/'elaboration-results.json';record=json.loads(parent.read_text());assert record['all_invocations_finished'] and len(record['elaborations'])==3
expected={'LargeSPIFlashROMRocketConfig':(268435456,1),'SmallSPIFlashRocketConfig':(1048576,0),'ManyPeripheralsRocketConfig':(268435456,1)}
resource_dir=root/'generators/testchipip/src/main/resources/testchipip'
resources={p.name:p for p in [resource_dir/'vsrc/SimSPIFlashModel.sv',resource_dir/'vsrc/SPIFlashMemCtrl.sv',resource_dir/'vsrc/plusarg_file_mem.sv',resource_dir/'csrc/plusarg_file_mem.cc',resource_dir/'csrc/plusarg_file_mem.h']}
results=[]
for row in record['elaborations']:
 assert row['returncode']==0
 source=Path(row['output']);assert all(matrix.digest(source/n)==h for n,h in row['products'].items())
 modules=collect(source/'FireSim.fir');all_reachable=reachable(modules,'TestHarness');target_reachable=reachable(modules,'ChipTop')
 models=[n for n in all_reachable if n.startswith('SimSPIFlashModel') and modules[n]['external']]
 assert len(models)==1 and models[0] not in target_reachable
 assert any(n.startswith('TLSPIFlash') for n in target_reachable)
 annotations=json.loads((source/'FireSim.anno.json').read_text());bound={}
 for a in annotations:
  if a.get('class')!='firrtl.transforms.BlackBoxInlineAnno':continue
  target=a.get('target','');module=target.split('|')[-1] if target.startswith('~') else target.split('.')[-1]
  if module!=models[0]:continue
  if a['name'] in bound:assert bound[a['name']]==a['text']
  bound[a['name']]=a['text']
 for name,p in resources.items():assert bound.get(name)==p.read_text(),name
 params={};current=None
 with (source/'FireSim.fir').open() as stream:
  for line in stream:
   match=re.match(r'^  (?:module|extmodule)\s+(\S+)\s*:',line)
   if match:current=match[1]
   elif current==models[0] and (m:=re.match(r'^    parameter (\w+) = (.+)',line)):
    params[m[1]]=json.loads(m[2])
 capacity,readonly=expected[row['target'].rsplit('.',1)[-1]]
 assert params['CAPACITY_BYTES']==capacity and params['READONLY']==readonly and params['PLUSARG']=='spiflash0',params
 results.append({'target':row['target'],'original_harness_elaborated':True,'reachable_target_definitions':len(target_reachable),'original_hardware_spi_controller_present':True,'file_memory_model_is_outside_chiptop':True,'source_parameters':params,'source_bound_resources':{n:matrix.digest(p) for n,p in resources.items()},'required_adaptation':'Preserve original controller and pad-control behavior; replace original host file-memory environment with a source-equivalent FireSim host bridge. Preserve SPI decoder/edge behavior and original plusarg image/read-only/write semantics. No exclusion of target based on host DPI model.'})
protocol=(resource_dir/'vsrc/SPIFlashMemCtrl.sv').read_text();commands=dict(re.findall(r"localparam (CMD_\w+)\s*=\s*8'h([0-9A-Fa-f]+)",protocol));assert len(commands)==14
result={'status':'source_reference_verified','targets':results,'source_protocol_commands':commands,'uniform_dummy_cycles_for_fast_reads':8,'original_spi_edges':'Capture on SCK rising, launch on SCK falling; asynchronous CS/reset protocol reset. SPI_FLASH_POSEDGE_ONLY is not enabled by the original model and must not be silently enabled.','file_memory_semantics':['Required +spiflash<ID>=<file> image; no invented zero/default image','Read-only short image returns zero past file length; writes ignored','Writable image must cover capacity; writes persist through shared mmap','Memory file contents persist across target reset; original memory access occurs on SCK rising only'],'native_firesim_support':'pending_source_equivalent_host_bridge_and_digital_pad_adapter','input_sha256':{str(parent):matrix.digest(parent),str(Path(__file__)):matrix.digest(__file__)},'scope':'Three exact original SPI target configurations elaborate and retain hardware controllers. Their required file-backed SPI environment is outside ChipTop. Source host DPI implementation requires a bridge adaptation; it does not prove target ineligibility. No native pass, protocol equivalence, platform or runtime claim.','full_matrix_complete':False}
matrix.write_json(out/'verification.json',result);print('All3original SPI targets verified;14command source protocol and host/target boundary retained; bridge remains pending',flush=True)
