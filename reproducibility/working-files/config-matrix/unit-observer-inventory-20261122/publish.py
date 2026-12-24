from pathlib import Path
import copy,json,math,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from chipyard_matrix import verify_sources
corefile=root/'.local/config-matrix/unittest-inventory-20261122/inventory.json';libraryfile=root/'.local/config-matrix/additional-unit-inventory-workload-20261122/inventory.json';core=json.loads(corefile.read_text());library=json.loads(libraryfile.read_text());verify_sources(core);verify_sources(library)
assert core['frontend']==library['frontend'] and core['frontend_sha256']==library['frontend_sha256']==matrix.digest(core['frontend'])
coreproof=root/'.local/config-matrix/unittest-platforms-20261122/source-verification.json';cp=json.loads(coreproof.read_text());assert cp['status']=='passed' and len(cp['complete_original_compositions'])==12
libproof=root/'.local/config-matrix/additional-unit-workload-platforms-20261122/source-verification-functional.json';lp=json.loads(libproof.read_text());assert lp['status']=='passed' and len(lp['complete_original_compositions'])==3
classifierfile=root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json';classifier=json.loads(classifierfile.read_text());assert matrix.digest(classifier['path'])==classifier['sha256']
refs={t['target']:t['proof'] for t in cp['complete_original_harness_fidelity']}
targets=[]
for t in core['targets']:
 if t['name'] not in cp['complete_original_compositions']:continue
 result=copy.deepcopy(t);proof=json.loads(Path(refs[t['name']]).read_text());original=next(Path(p) for p in proof['input_sha256'] if '-original/' in p and p.endswith('/FireSim.fir'));result.update(original_harness_fir=str(original),original_harness_fir_sha256=matrix.digest(original));targets.append(result)
for t in library['targets']:
 if t['name'] not in lp['complete_original_compositions']:continue
 result=copy.deepcopy(t);original=root/'.local/config-matrix/additional-unit-fidelity-20261122'/(t['name'].rsplit('.',1)[-1]+'-original')/'FireSim.fir';result.update(original_harness_fir=str(original),original_harness_fir_sha256=matrix.digest(original));targets.append(result)
assert len(targets)==15 and len({t['name'] for t in targets})==15
manifest=copy.deepcopy(library);manifest['inherited_additional_unit_targets']=manifest.pop('targets');manifest['inherited_additional_unit_fragments']=manifest.pop('fragments',[])
manifest['targets']=targets;manifest['fragments']=copy.deepcopy(core['fragments']+library['fragments'])
for k,h in core['sources'].items():
 assert k not in manifest['sources'] or manifest['sources'][k]==h;manifest['sources'][k]=h
recipe=out/'observer-recipe.json';matrix.write_json(recipe,{'event':'Original TestHarness io.success high cycles excluding its reset, on its unchanged clock','prints':'All original source statements retained as actual PrintFOps by native import; importer-fused assertion diagnostics remain original assertions','observers_opt_in':True,'module_definitions_byte_identical':True,'embedded_sidecar_mirrors_updated_together':True,'original_randomized_workloads_preserved_before_observation':True})
files=[Path(__file__),recipe,Path(classifier['path'])]+[root/'automation/config_matrix'/n for n in ['unit_test_observers.py','unit_observer_run.py','freeze_testchip_tables.py','hardware_fidelity.py']]+[Path(t['original_harness_fir']) for t in targets]
for p in files:manifest['sources'][str(p.relative_to(root))]=matrix.digest(p)
manifest.update(unit_observer_runner_sha256=matrix.digest(root/'automation/config_matrix/unit_observer_run.py'),unit_observer_import_compiler={'path':classifier['path'],'sha256':classifier['sha256']},unit_observer_recipe={'path':str(recipe),'sha256':matrix.digest(recipe)},observer_parent_inventories=[{'path':str(p),'sha256':matrix.digest(p)} for p in [corefile,libraryfile]],observer_source_admission_proofs=[{'path':str(p),'sha256':matrix.digest(p)} for p in [coreproof,libproof]],scope='Opt-in actual success-counter and ordinary-printf observers for15source-complete original standalone unit recipes. Complete source harness fidelity enforced before observation; all source module definition bytes retained, original stochastic TestChip tables pinned. Counter/print/assertion flags are checked for actual nonempty feature activation. All inherited Chipyard/unit/library target and parameterized-fragment records retained; unresolved host, source-parameter and VLSI-purpose cases remain pending. Full Chipyard/FireSim/platform matrix incomplete.')
manifest['planned_rows']=len(targets)*len(manifest['platforms'])*math.prod(map(len,manifest['axes'].values()));verify_sources(manifest);matrix.write_json(out/'inventory.json',manifest);print('Observer inventory source-admitted15recipes;3parameterized fragments; all parent records retained',flush=True)
