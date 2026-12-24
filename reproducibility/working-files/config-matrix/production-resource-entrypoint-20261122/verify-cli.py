from pathlib import Path
import json,sys,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/tools'));import firesim_compile_resources as pub
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());proof=load(out/'production-flow-verification.json');assert proof['status']=='passed_real_compile_publication_cache_invalidation_and_resource_cleanup';receipt=out/'published/.goldengate-circt-complete.json';r=load(receipt);request=r['request'];identity=request['compiler'];binary=Path(identity['binary']['path']);assert pub.matches(identity['binary']);assert all(D(p)==h for p,h in proof['input_sha256'].items());names=['VERSION','output_names','reusable','compile_design','compiler'];original={n:getattr(pub._bootstrap,n) for n in names};calls=[]
def compiler(options):
 calls.append('frozen_compiler_selection');assert pub.matches(identity['binary']);return binary,identity
def forbid(*a,**k):raise AssertionError('a cache-hit CLI invocation must not invoke native compilation')
pub.compiler=compiler;pub.checked_owned=forbid
common=['firesim_compile_resources.py','--source-dir',str(root/'sims/firesim/sim/goldengate-circt'),'--build-root',str(out/'unused-build-root'),'--circt-prefix',str(root/'.conda-env/riscv-tools'),'--jobs','1']
def main(args):
 sys.argv=common+args
 try:return pub.main()
 finally:assert all(getattr(pub._bootstrap,n) is v for n,v in original.items()),'bootstrap policy leaked outside scoped invocation'
before={n:(D(out/'published'/n),(out/'published'/n).stat().st_mtime_ns) for n in r['outputs']}
assert main(['--input',request['firrtl']['path'],'--annotations',request['annotations']['path'],'--output-dir',str(out/'published'),'--base',request['base'],'--platform',request['platform'],'--platform-config',request['platform_config'],'--',*request['flags']])==0
assert all((D(out/'published'/n),(out/'published'/n).stat().st_mtime_ns)==v for n,v in before.items())
assert main(['--bootstrap-only'])==0
try:main([])
except SystemExit as e:assert e.code==2
else:raise AssertionError('missing CLI inputs were accepted')
assert len(calls)==2
record=dict(status='passed_actual_production_CLI_cache_bootstrap_and_policy_restoration',producer_sha256=D(Path(__file__)),publication_receipt_sha256=D(receipt),production_flow_sha256=D(out/'production-flow-verification.json'),compiler_sha256=D(binary),checks=['real_argparse_CLI_published_cache_hit_no_native_recompile_or_output_rewrite','bootstrap_only_selects_same_frozen_compiler','missing_arguments_rejected','legacy_bootstrap_globals_restored_after_success_and_error'],scope='Actual new entrypoint and original bootstrap CLI, injecting selection of already verified frozen compiler only. Real native compilation and full publication verified separately. Does not claim new bootstrap rebuild, frontend-overlap subprocess or SDK runtime.',full_matrix_complete=False)
(out/'CLI-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'])
