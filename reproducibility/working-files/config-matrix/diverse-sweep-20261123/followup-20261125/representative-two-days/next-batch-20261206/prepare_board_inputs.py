#!/usr/bin/env python3
"""Elaborate the four board memory variants and pin their compiler inputs."""
import fcntl
import json
import os
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[5]
sys.path.insert(0, str(ROOT/'automation/config_matrix'))
import matrix
import chipyard_matrix

WIDGETS = {
    'CTCFireSimConfig': ('CTCBridgeModule', 1),
    'FireSimCIRCTNICRocketConfig': ('SimpleNICBridgeModule', 1),
    'FireSimCIRCTTwoNICRocketConfig': ('SimpleNICBridgeModule', 2),
    'SupernodeFireSimRocketConfig': ('BlockDevBridgeModule', 4),
}


def main():
    inventory = json.loads((OUT/'frontend/inventory.json').read_text())
    chipyard_matrix.verify_sources(inventory)
    assert matrix.digest(inventory['frontend']) == inventory['frontend_sha256']
    env = dict(os.environ, RISCV=str(ROOT/'.conda-env/riscv-tools'))
    env['PATH'] = os.pathsep.join((str(ROOT/'.conda-env/bin'),env['RISCV']+'/bin',env['PATH']))
    for name in inventory['board_fit_variants']:
        spec = next(t for t in inventory['targets'] if t['name']==name)
        path = OUT/'frontend/inputs'/matrix.input_identity(inventory,spec)
        if (path/'result.json').exists():
            continue
        cmd = [inventory['java'],'-Xmx6G','-cp',inventory['frontend'],'chipyard.Generator',
               '--target-dir',str(path),'--name','FireSim','--top-module','firechip.chip.FireSim',
               '--configs',','.join(spec['configs'])]
        with (ROOT/'.local/config-matrix/frontend.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = matrix.execute(cmd,path,900,env)
            if result['returncode']:
                raise RuntimeError(f'Elaboration failed: {path / "stderr.log"}')
            resources, snapshots = matrix.snapshot_blackboxes(path)
        anno = path/'FireSim.anno.json'
        annotations = json.loads(anno.read_text())
        short = name.rsplit('.',1)[1]
        widget, count = WIDGETS[short]
        observed = sum(a.get('widgetClass','').split('.')[-1]==widget for a in annotations)
        assert observed == count, (short,widget,observed)
        spans = {}
        for a in annotations:
            if a.get('widgetClass') != 'midas.models.FASEDMemoryTimingModel':
                continue
            key = a['widgetConstructorKey']
            region = key['memoryRegionName']
            addresses = key['axi4Edge']['address']
            low, high = spans.get(region,(1<<62,-1))
            spans[region] = (min(low,*(x['base'] for x in addresses)),
                             max(high,*(x['base']|x['mask'] for x in addresses)))
        regions = {label: high-low+1 for label,(low,high) in spans.items()}
        nregions = 4 if short=='SupernodeFireSimRocketConfig' else 1
        assert len(regions)==nregions and set(regions.values())=={(1<<30)//nregions}, regions
        products = dict(resources)
        for artifact in (path/'FireSim.fir', anno):
            products[artifact.name] = matrix.digest(artifact)
        matrix.write_json(path/'result.json',dict(result,target=name,configs=spec['configs'],
                          products=products,resources=snapshots, input_schema=matrix.INPUT_SCHEMA,
                          status='elaborated',board_fit={'regions':regions,'widget':widget,'widget_count':observed}))
        print(name, regions, widget, observed, flush=True)


if __name__=='__main__':
    main()
