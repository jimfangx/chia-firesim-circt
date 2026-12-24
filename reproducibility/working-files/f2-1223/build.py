from common import *
from concurrent.futures import ThreadPoolExecutor
def build(t):
    d=D/t
    try:
        spec=design(t)
        verified=read(source/'prepared'/t/'frozen-inputs.json')
        frozen=fs.prepare(repo,t,d,spec)
        def products(x):return {Path(f['path']).name:f['sha256'] for f in x['files']}
        assert products(frozen)==products(verified) and verified['quintuplet']==frozen['quintuplet']
        recipe=spec['recipe_name']
        entry=deploy/'built-hwdb-entries'/recipe
        if entry.exists():shutil.copy2(entry,d/'previous-hwdb.yaml')
        previous=repo/'sims/firesim/sim/output/f2'/frozen['quintuplet']
        if previous.exists(): previous.rename(d/'previous-driver')
        start=time.time()
        state(t,'building',started=now(),recipe=recipe,compiler_sha256=read(source/(t+'.json'))['compiler'])
        log=fs.run_manager(repo,d,'buildbitstream',recipes,['-q'],timeout=28800)
        if not entry.is_file() or entry.stat().st_mtime<start:raise ValueError('No new FPGA image entry')
        hw=yaml.safe_load(entry.read_text())
        agfi=hw[recipe]['agfi']
        assert re.fullmatch('agfi-[0-9a-f]+',agfi)
        if (d/'previous-hwdb.yaml').exists():assert yaml.safe_load((d/'previous-hwdb.yaml').read_text())[recipe]['agfi']!=agfi
        hw[recipe].update(deploy_quintuplet_override=frozen['quintuplet'],deploy_makefrag_override=str(repo/'generators/firechip/chip/src/main/makefrag/firesim'))
        candidate=d/'candidate-hwdb.yaml'
        candidate.write_text(yaml.safe_dump(hw,sort_keys=False))
        state(t,'image_ready',agfi=agfi)
        write(d/'built.json',dict(target=t,agfi=agfi,hwdb=fs.record(candidate),manifest=fs.record(d/'frozen-inputs.json'),time=now()))
    except Exception as error:
        traceback.print_exc()
        state(t,'build_error',error=str(error))
if __name__=='__main__':
    guard=lock('build')
    selected=sys.argv[1:] or targets
    assert len(set(selected))==len(selected) and all(t in targets for t in selected)
    for t in selected:
        (D/t).mkdir()
        state(t,'queued')
    with ThreadPoolExecutor(3) as pool:
        for i,t in enumerate(selected):
            if 0<i<3:time.sleep(12)
            pool.submit(build,t)
    write(D/'build-finished.json',{'time':now()})
