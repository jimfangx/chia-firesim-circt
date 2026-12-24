from pathlib import Path
import json, os, sys
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'multi-uart'
sys.path.insert(0, str(root / 'automation/config_matrix')); import matrix
compiler = work / 'compiler-05a867b98320f089d8a6763af6f3980fa726f018cae1306f03da9cb0fb1b4823'
inventory = json.loads((work / 'catalog/inventory.json').read_text()); environment = dict(os.environ)
environment['RISCV'] = str(root / '.conda-env/riscv-tools')
environment['PATH'] = str(root / '.conda-env/bin') + ':' + environment['RISCV'] + '/bin:' + environment.get('PATH','')
rows = []
for target in ['chipyard.MultiUART2RocketConfig']:
    source = work / 'feature-probes-no-uart' / target / 'input'
    composition = ['chipyard.config.WithNoUART', 'firechip.chip.WithCIRCTFeatureChecks'] + next(t['configs'] for t in inventory['targets'] if t['name'] == target)
    command = [inventory['java'],'-Xmx4G','-cp',inventory['frontend'],'chipyard.Generator','--target-dir',str(source),
               '--name','FireSim','--top-module','firechip.chip.FireSim','--configs',','.join(composition)]
    import fcntl
    with (base / 'frontend.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = matrix.execute(command, source, 900, environment)
        extra, resources = matrix.snapshot_blackboxes(source) if result['returncode'] == 0 else ({}, [])
    products = {n:matrix.digest(source/n) for n in ['FireSim.fir','FireSim.anno.json'] if (source/n).exists()}; products.update(extra)
    result.update(target=target,configs=composition,products=products,resources=resources,
                  frontend_sha256=inventory['frontend_sha256'],input_schema=matrix.INPUT_SCHEMA,
                  status='elaborated' if result['returncode']==0 and len(products)>=2 else 'elaboration_failed')
    matrix.write_json(source/'result.json',result); assert result['status']=='elaborated',result['stderr_tail']
    annotations=json.loads((source/'FireSim.anno.json').read_text())
    probes=[a for a in annotations if a.get('class','').endswith('AutoCounterFirrtlAnnotation') and not a.get('coverGenerated',False)]
    assert probes,'explicit source counters missing'
    print(target,'elaborated non-cover counter events',len(probes),flush=True)
    for counter in ['WithAutoCounter','WithAutoCounterPrintf']:
        for platform in ['f2','nitefury']:
            recipe='_'.join([counter,'WithSynthAsserts','WithPrintfSynthesis','WithMultiCycleRamModels',
                             'WithModelMultiThreading','FRFCFS64GBQuadRankLLC4MB',matrix.PLATFORMS[platform]])
            case={'target':target,'source':str(source),'counter':counter,'memory':'FRFCFS64GBQuadRankLLC4MB',
                  'platform':platform,'recipe':recipe,'explicit_probes':True,'uart_count':0,'without_uart':True}
            out=work/'feature-probe-no-uart-compiles'/(target+'-'+counter+'-'+platform)
            command=[str(compiler),str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),
                     '--output-dir',str(out/'candidate'),'--compile-baseline','--platform-config',recipe,'--nic-mode=normal']
            compiled=matrix.execute(command,out,3600,environment);compiled.update(case=case,compiler_sha256=matrix.digest(compiler),
                source_receipt=str(source/'result.json'),source_receipt_sha256=matrix.digest(source/'result.json'))
            if compiled['returncode']==0:
                compiled['products'],error=matrix.complete_files(out/'candidate',platform);assert error is None,error
            matrix.write_json(out/'result.json',compiled);rows.append(compiled)
            print(out.name,compiled['returncode'],compiled['stderr_tail'][-700:],flush=True)
matrix.write_json(work/'feature-probe-no-uart-results.json',rows)
assert len(rows)==4 and all(d['returncode']==0 for d in rows)
