from pathlib import Path
import datetime
import gzip
import hashlib
import json
import re
import subprocess
import time

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr-mmio'
target = root / 'sims/firesim/sim/goldengate-circt/test/Support/Inputs/MultiFASEDDDRHeader'
target.mkdir(exist_ok=True)
tool = json.loads((work / 'header-test.json').read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(tool['path']) == tool['sha256']
cases = [
    ('quad-fcfs', 'chipyard.QuadChannelRocketConfig-corigin-FCFS16GBQuadRank', 'programming-34-fcfs'),
    ('chiplet-frfcfs-llc', 'chipyard.MultiSimSymmetricChipletRocketConfig-f2-FRFCFS64GBQuadRankLLC4MB', 'programming-36-frfcfs-llc')]
rows = []
for label, name, schema_name in cases:
    receipt = work / 'production-headers' / name / 'verification.json'
    while not receipt.exists(): time.sleep(5)
    proof = json.loads(receipt.read_text())
    full = work / 'validated/progress' / name / 'candidate/post-fame-fpga-top.mlir'
    out = work / 'header-fixtures' / label
    out.mkdir(parents=True, exist_ok=True)
    projected = out / 'projected.mlir'; header = out / 'fased.const.h'
    commands = [[tool['path'], '--project-fixture', str(full), str(projected)],
                [tool['path'], '--multi', str(projected), str(header)]]
    for command, log in zip(commands, ['projection.log', 'native.log']):
        with (out / log).open('w') as stream:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)
    assert sha(header) == proof['independent_header_sha256']
    original_receipt = json.loads(Path(proof['receipt']).read_text())
    source = Path(original_receipt['source_receipt']).parent / 'FireSim.anno.json'
    constructors = [row for row in json.loads(source.read_text()) if row.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    assert len(constructors) == proof['models']
    anno = target / (label + '.anno.json'); anno.write_text(json.dumps(constructors, indent=2) + '\n')
    archive = target / (label + '.mlir.gz'); archive.write_bytes(gzip.compress(projected.read_bytes(), mtime=0))
    schema = root / '.local/config-matrix/ddr-organizations/source' / schema_name / 'catalogue.json'
    saved = target / (label + '.registers.json'); saved.write_bytes(schema.read_bytes())
    rows.append(dict(label=label, file=archive.name, sha256=sha(archive), uncompressed_sha256=sha(projected),
        constructors=anno.name, constructors_sha256=sha(anno), models=proof['models'],
        register_schema=saved.name, register_schema_sha256=sha(saved), expected_header_sha256=sha(header),
        source_receipt=proof['receipt'], source_receipt_sha256=sha(proof['receipt']),
        source_snapshot_sha256=sha(full), source_constructor_file_sha256=sha(source),
        source_register_schema_sha256=sha(schema), projection_commands=commands,
        header_test_sha256=tool['sha256']))
    print(label, 'projected header is byte identical', flush=True)
(target / '.gitignore').write_text('!*.mlir.gz\n')
metadata = dict(generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), fixtures=rows,
    scope='Two original-target typed DDR header interface projections. Preserve all checked control hierarchy, per-model identities, registries, clock/reset and constructor metadata. Uninspected datapath bodies are removed. Projected header output is byte identical to the verified full original snapshot; constructor annotation fixtures retain exact original FASED rows in source order. Original Scala register schemas are retained without alteration. No datapath simulation is claimed by these fixtures.')
(target / 'provenance.json').write_text(json.dumps(metadata, indent=2) + '\n')
