from pathlib import Path
from collections import Counter
import datetime
import json
import re
import shutil
import sys

ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
read=lambda name:json.loads((work/name).read_text())
image=read('compiler.json');build=read('build.json');assert build['returncode']==0 and build['sources_unchanged'] and build['protected_preserved']
assert all(matrix.digest(p)==h for p,h in build['source_sha256'].items())
assert all(matrix.digest(p)==h for p,h in build['protected_sha256'].items())
assert matrix.digest(image['path'])==image['sha256']
ctest=read('cycle-ctest.json');assert ctest['returncode']==0 and ctest['binary_preserved']
log=(work/'cycle-LastTest.log').read_text();counts=[int(n)for n in re.findall(r'(\d+) (?:native cycle|multi-channel) scheduling comparisons',log)]
assert sum(counts)==169216 and len(counts)==7
diff=read('differential.json');assert diff['passed'] and len(diff['cases'])==3
cycles=0
for row in diff['cases']:
    case=row['case'];assert matrix.digest(work/('source-'+case)/'PeekPokeReference.v')==row['source_rtl_sha256']
    assert matrix.digest(work/('engine-'+case+'.sv'))==row['native_rtl_sha256']
    cycles+=int(re.search(r'checks=(\d+)',row['output'])[1])
assert cycles==39099
installed=read('final-installed-canonical.json');assert installed['returncode']==0 and installed['caller_modules_preserved']==1409
assert read('replay-gpio-final.json')['compiler_sha256']==image['sha256']
assert read('replay-gpio-final.json')['returncode']==1
assert read('replay-gpio-final.json')['graph_sha256']==installed['actual_graph_sha256']
# The exported/simulated engine uses this identical canonical builder. The
# later source edits strengthened entry validation and signed dispatch only.
header=ROOT/'sims/firesim/sim/goldengate-circt/include/goldengate/PeekPokeMultiPort.h'
first_header=work/'build-source-snapshot'/header.relative_to(ROOT)
assert matrix.digest(header)==matrix.digest(first_header)
regression=read('final-regressions.json');assert regression['passed'] and regression['compiler_sha256']==image['sha256'] and len(regression['cases'])==3
groups=Counter(v for row in regression['cases'] for v in row['classifications'].values());assert groups=={'identical':38,'output_path_only':2}
for row in regression['cases']:
    directory=Path(row['command'][row['command'].index('--output-dir')+1]);actual,error=matrix.complete_files(directory,row['platform'])
    assert not error and actual==row['products']
epoch=work/'evidence-snapshot';assert not epoch.exists()
files=[p for p in work.rglob('*')if p.is_file()and not any(part.endswith('-obj')or part=='__pycache__'for part in p.relative_to(work).parts)]
files += [ROOT/'automation/config_matrix/reference/PeekPokeReference.scala',
          ROOT/'sims/firesim/sim/goldengate-circt/test/Support/PeekPokeMultiPortProbe.cpp',
          ROOT/'sims/firesim/sim/midas/src/main/scala/midas/widgets/Lib.scala',
          ROOT/'sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala',
          ROOT/'sims/firesim/sim/midas/src/main/scala/midas/widgets/PeekPokeIO.scala',
          ROOT/'automation/config_matrix/matrix.py']
previous=ROOT/'.local/config-matrix/gpio-peekpoke-frontend'
files += [previous/'inventory.json',previous/'verification.json',previous/'frontend-build.json']
for case in ['gpio','wide-signed','reset-only']:files.append(previous/('source-reference-'+case)/'key.json')
for key in ['actual_graph_sha256','previous_graph_sha256']:assert installed[key]
files += [Path(installed['command'][3]),Path(installed['command'][4])]
replay=read('replay-gpio-final.json');input_fir=Path(replay['command'][1]);files +=[input_fir,input_fir.parent/'FireSim.anno.json',input_fir.parent/'FireSim.frontend.anno.json',input_fir.parent/'result.json']
records=[]
for source in sorted(set(files)):
    target=epoch/source.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);before=matrix.digest(source)
    shutil.copy2(source,target);assert matrix.digest(target)==before==matrix.digest(source)
    records.append({'original':str(source),'snapshot':str(target.relative_to(epoch)),'sha256':before,'bytes':target.stat().st_size})
matrix.write_json(epoch/'manifest.json',{'files':records})
verification={'passed':True,'scope':'Native multi-channel PeekPoke cycle engine only; MMIO/publication remains pending',
 'compiler_sha256':image['sha256'],'compiler_promoted':False,'native_source_epoch':str(work/'final-build-source-snapshot/manifest.json'),
 'native_source_epoch_sha256':matrix.digest(work/'final-build-source-snapshot/manifest.json'),'native_source_files':len(build['source_sha256']),
 'ir_behavior_comparisons':169216,'new_multi_channel_comparisons':120000,'retained_legacy_comparisons':49216,
 'multi_channel_behavior_families':5,'atomic_rejection_cases':23,'original_source_rtl_cases':3,'original_source_rtl_cycles':cycles,
 'rtl_cases':['GPIO2pokes32peeks/decoupling2','mixedUIntSInt65/40/95/33/decoupling5','resetOnly/decoupling2'],
 'source_widget_computation_rewritten':False,'actual_production_engine_matches_canonical_definition':True,
 'actual_production_caller_module_definitions_preserved':1409,'existing_whole_compile_regressions':3,
 'byte_identical_regression_products':38,'output_path_only_regression_products':2,
 'gpio_whole_compile_passed':False,'gpio_stage_reached':'PeekPoke STEP queue and MMIO bank',
 'remaining_failure':read('replay-gpio-final.json')['remaining_failure'],
 'remaining_work':['Implement source-exact chunk banks and STEP queue for variable input/output layouts.',
                   'Replace fixed7-word MCR transport sizing and validate dynamic driver port maps and routes.',
                   'Replay complete GPIO compiles, SDK/RTL checks and full platform/profile matrix; other goal scope remains active.'],
 'evidence_snapshot':str(epoch/'manifest.json'),'evidence_snapshot_sha256':matrix.digest(epoch/'manifest.json'),
 'snapshot_files':len(records),'full_matrix_complete':False,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
matrix.write_json(work/'verification.json',verification);print(json.dumps(verification,indent=2),flush=True)
