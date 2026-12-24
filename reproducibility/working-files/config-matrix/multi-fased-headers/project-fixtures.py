from pathlib import Path
import gzip,hashlib,json,shutil,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-headers';dest=root/'sims/firesim/sim/goldengate-circt/test/Support/Inputs/MultiFASEDHeader';meta=json.loads((w/'native-test.json').read_text());prov=json.loads((dest/'provenance.json').read_text());backup=w/'full-snapshot-fixtures';backup.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
shutil.copy2(dest/'provenance.json',backup/'provenance.json')
for fixture in prov['fixtures']:
 source=Path(fixture['original_snapshot']);out=w/'projected-fixtures'/fixture['label'];out.mkdir(parents=True,exist_ok=True);projected=out/'input.mlir';command=[meta['path'],'--project-fixture',str(source),str(projected)]
 with (out/'projection.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
 header=out/'fased.const.h';check=[meta['path'],'--multi',str(projected),str(header)]
 with (out/'validation.log').open('w') as log:subprocess.run(check,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
 name=Path(fixture['original_snapshot']).parent.parent.name;actual=w/'snapshots'/name/'fased.const.h';assert header.read_bytes()==actual.read_bytes(),'projected interfaces changed generated driver header'
 archive=dest/fixture['file'];shutil.copy2(archive,backup/archive.name);archive.write_bytes(gzip.compress(projected.read_bytes(),mtime=0));fixture.update(original_snapshot_sha256=fixture['uncompressed_sha256'],sha256=sha(archive),uncompressed_sha256=sha(projected),projection_command=command,validation_command=check,expected_header_sha256=sha(actual),projection_tool_sha256=meta['sha256']);print(fixture['label'],projected.stat().st_size,archive.stat().st_size,flush=True)
prov['scope']='Original-target typed header projections. Control wrapper bodies, register/catalog metadata, MCRFile and live instance paths are retained. Engine/register-bank interfaces retain their original types and constructors; their datapath bodies and unrelated module bodies are omitted. Every projected fixture verifies and emits exactly the same header as the complete original snapshot. This validates the software header contract, not functional RTL behavior or a complete simulator. External RTL paths in retained annotations are historical and are not read.'
(dest/'provenance.json').write_text(json.dumps(prov,indent=2)+'\n')
