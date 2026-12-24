from pathlib import Path
import copy, hashlib, json, re, shutil, sys

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
parent=root/'.local/config-matrix/spi-flash-frontend-20261122/native-matrix/inventory.json'
manifest=copy.deepcopy(json.loads(parent.read_text()))
manifest['sources'][str(Path(__file__).relative_to(root))]=matrix.digest(__file__)
reference=root/'.local/config-matrix/spi-flash-frontend-20261122'
original=json.loads((reference/'elaboration-results.json').read_text())
assert original['all_invocations_finished']
record={'status':'running','targets':[],'full_matrix_complete':False}
for step in original['elaborations']:
    if step['mode']!='firesim':continue
    target=next(t for t in manifest['targets'] if t['name']==step['target'])
    source=Path(step['output']);dest=out/'inputs'/matrix.input_identity(manifest,target)
    shutil.copytree(source,dest)
    text=(dest/'FireSim.fir').read_text();annotations=json.loads((dest/'FireSim.anno.json').read_text())
    event={'class':'midas.InternalAutoCounterFirrtlAnnotation','target':'~FireSim|TLSPIFlash>auto.io_out.cs[0]',
           'clock':'~FireSim|TLSPIFlash>clock','reset':'~FireSim|TLSPIFlash>reset',
           'label':'configmatrix_spi_cs_high_periph_cycles',
           'description':'Original SPI controller CS-high peripheral-clock cycles, excluding controller reset; counts idle/CS-high time, not transfers',
           'opType':{'class':'midas.targetutils.PerfCounterOps$Accumulate$'},'coverGenerated':False}
    assert not any(a.get('label')==event['label'] for a in annotations)
    after=annotations+[event]
    m=re.search(r'(?m)^circuit[^\n]*:\s*%\[',text);assert m
    start=m.end()
    while text[start].isspace():start+=1
    embedded,end=json.JSONDecoder().raw_decode(text,start)
    assert embedded==annotations and text[end:end+1]==']'
    updated=text[:start]+json.dumps(after,indent=2)+text[end:]
    a=re.search(r'(?m)^  (?:module|extmodule)\s',text).start();b=re.search(r'(?m)^  (?:module|extmodule)\s',updated).start()
    assert text[a:]==updated[b:]
    (dest/'FireSim.fir').write_text(updated)
    for n in ['FireSim.anno.json','FireSim.frontend.anno.json']:(dest/n).write_text(json.dumps(after,indent=2)+'\n')
    fidelity=compare(source/'FireSim.fir',dest/'FireSim.fir','ChipTop');assert fidelity['status']=='passed'
    proof=out/(step['target'].rsplit('.',1)[-1]+'-source-fidelity.json');matrix.write_json(proof,fidelity)
    products={str(p.relative_to(dest)):matrix.digest(p) for p in dest.rglob('*') if p.is_file()}
    matrix.write_json(dest/'result.json',{'status':'elaborated','input_schema':matrix.INPUT_SCHEMA,'target':target['name'],
        'configs':target['configs'],'products':products,'resources':step['resources'],'original_elaboration':step,
        'annotation_overlay':event,'scope':'Original complete target definitions unchanged; only SPI CS-high counter metadata added in the original peripheral clock/reset domain. Separate inventory identity pins observer source.'})
    record['targets'].append({'target':target['name'],'event':event,'input_dir':str(dest),'products':products,
        'source_fidelity_sha256':matrix.digest(proof),'original_target_definitions':fidelity['identical_reachable_definitions']})
manifest['scope']+=' Metadata-only original SPI CS-high peripheral-cycle observation; feature activation and full option/platform verification remain required.'
matrix.write_json(out/'inventory.json',manifest)
record.update(status='passed',input_sha256={str(p):matrix.digest(p) for p in [Path(__file__),parent,out/'inventory.json',reference/'elaboration-results.json']},
    scope='All3original ChipTop graphs unchanged, explicit CS-high event on original TLSPIFlash500MHzclock. No hardware functionality, runtime or feature-activation claim until independently validated.')
matrix.write_json(out/'source-observers.json',record)
print('Three genuine SPI peripheral CS-high observers prepared with distinct input identities',flush=True)
