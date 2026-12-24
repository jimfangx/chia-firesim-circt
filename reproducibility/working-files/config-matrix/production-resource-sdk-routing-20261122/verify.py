from pathlib import Path
import json,subprocess,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sdk=root/'sims/firesim/sim/midas/src/main/cc';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
variables=['verilator_cc','vcs_cc','xcelium_cc','VERILATOR_FLAGS','VCS_FLAGS','xcelium_rtl_flags']
query=out/'query.mk';query.write_text('include '+str(sdk/'Makefile.resources')+'\n.PHONY: resource-query\nresource-query:\n'+''.join('\t$(file >$(QUERY_OUT)/'+v+'.txt,$('+v+'))\n' for v in variables)+'\t@:\n')
pins={str(p):D(p) for p in [Path(__file__),query,sdk/'Makefile.resources',sdk/'Makefile',*[sdk/'rtlsim'/('Makefrag-'+s) for s in ['verilator','vcs','xcelium']]]};checks=[]
for name,directory in [('mixed',root/'.local/config-matrix/resource-package-contract-20261122/published'),('legacy',root/'.local/config-matrix/gcd-hls-busy-recovery-20261122/rows/52193260912f9a200aab4fc0340dd88e8fc79fe1e33e644c82a15cff90eab156/candidate')]:
 dest=out/name;dest.mkdir(exist_ok=True)
 cmd=['make','--no-print-directory','-p','-f',str(query),'resource-query','PLATFORM=f2','GEN_DIR='+str(directory),'GEN_FILE_BASENAME=FireSim-generated','DRIVER_NAME=resource-probe','DRIVER='+str(root/'.local/config-matrix/resource-package-contract-20261122/driver.cpp'),'QUERY_OUT='+str(dest)]
 r=subprocess.run(cmd,cwd=sdk,capture_output=True,text=True);(dest/'make-database.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
 values={v:(dest/(v+'.txt')).read_text().split() for v in variables}
 for v in variables[:3]:
  assert (str(directory/'helper.cpp') in values[v])==(name=='mixed'),(name,v)
  assert not any(x.endswith('.conf') for x in values[v])
 for v in variables[3:]:assert '+incdir+'+str(directory) in values[v],v
 targets=['Vresource-probe','Vresource-probe-debug','resource-probe','resource-probe-debug','resource-probe-post-synth','resource-probe-post-synth-debug','libfiresim.so','Xresource-probe.xcelium.d']
 for target in targets:
  line=next(x for x in r.stdout.splitlines() if x.startswith(str(directory/target)+':'))
  if name=='mixed':
   assert all(str(directory/n) in line.split() for n in ['helper.cpp','helper.h','offset.vh','extra.svh','FireSim-generated.dpi-sources.f']),(target,line)
  else:assert 'helper.cpp' not in line
 checks.append(dict(name=name,command=cmd,expanded=values,checked_target_dependencies=targets,database_sha256=D(dest/'make-database.log')))
assert all(D(p)==h for p,h in pins.items());before=json.loads((out/'source-before.json').read_text());assert D(sdk/'Makefile')==before[str(sdk/'Makefile')]['sha256']
record=dict(status='passed_canonical_SDK_resource_wrapper_all_three_simulator_paths_and_legacy',input_sha256=pins,checks=checks,scope='Actual unmodified SDK Makefile and simulator makefrags, canonical resource wrapper. Verify actual three C++ source variables, each simulator preprocessor include flags, and eight concrete simulator/shared-library dependencies; original legacy no-list input also passes. This is make expansion and dependency validation, not SDK metasim compilation or link.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'])
