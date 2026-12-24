from pathlib import Path
import hashlib, json, re

out = Path(__file__).resolve().parent
module_re = re.compile(r'^  (?:module|extmodule) (\S+)\s*:')
instance_re = re.compile(r'^    inst (\S+) of (\S+)')
location_re = re.compile(r' @\[[^\]]*\]')
def collect(path):
    modules = {}
    current, hasher, instances = None, None, None
    with path.open() as lines:
        for line in lines:
            match = module_re.match(line)
            if match:
                if current:
                    modules[current] = {'sha256': hasher.hexdigest(), 'instances': instances}
                current, hasher, instances = match[1], hashlib.sha256(), []
            if current:
                hasher.update(location_re.sub('', line).encode())
                match = instance_re.match(line)
                if match:
                    instances.append({'instance': match[1], 'module': match[2]})
    if current:
        modules[current] = {'sha256': hasher.hexdigest(), 'instances': instances}
    return modules
def reachable(modules, name):
    result = set()
    def visit(name):
        assert name in modules, name
        if name in result: return
        result.add(name)
        for instance in modules[name]['instances']: visit(instance['module'])
    visit(name)
    return result

paths = [out / n / 'FireSim.fir' for n in ['repaired-original-harness', 'repaired-firesim-harness']]
original, adapted = [collect(p) for p in paths]
before, after = [reachable(m, 'ExampleRocketSystem') for m in [original, adapted]]
identical = sorted(n for n in before & after if original[n]['sha256'] == adapted[n]['sha256'])
changed = sorted(n for n in before & after if original[n]['sha256'] != adapted[n]['sha256'])
cores = sorted(n for n in after if re.fullmatch(r'RocketTile(?:_\d+)?', n))
clusters = sorted(n for n in after if re.fullmatch(r'Cluster(?:_\d+)?', n))
assert len(cores) == 7 and len(clusters) == 4
assert all(n in identical for n in cores + clusters), (cores, clusters, changed)
for cluster in clusters:
    assert original[cluster]['instances'] == adapted[cluster]['instances']
record = {'scope': 'Original repaired TestHarness versus repaired FireSim harness, target module text after removing source locations. Debug clockGate=false is the pre-existing FireSim adaptation; altered debug definitions are listed explicitly.',
          'input_sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
          'original_target_definitions': len(before), 'adapted_target_definitions': len(after),
          'identical_definitions': identical, 'changed_definitions': changed,
          'only_original_definitions': sorted(before - after), 'only_adapted_definitions': sorted(after - before),
          'core_definitions': cores, 'cluster_definitions': clusters,
          'all_seven_core_and_four_cluster_definitions_identical': True,
          'cluster_instance_hierarchy': {n: adapted[n]['instances'] for n in clusters}}
(out / 'target-module-comparison.json').write_text(json.dumps(record, indent=2) + '\n')
print('Cluster target comparison:', len(identical), 'identical;', len(changed), 'changed;',
      '7 core and 4 cluster definitions identical', flush=True)
print('Changed:', changed, 'Removed:', sorted(before - after), 'Added:', sorted(after - before), flush=True)
