"""Resolve historic evidence through the immutable source/executable archive."""
from pathlib import Path
import hashlib,json,datetime
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
proof=json.loads((w/'verification.json').read_text());assert proof['passed'];manifest=Path(proof['source_executable_archive']);assert sha(manifest)==proof['source_executable_archive_sha256'];rows=json.loads(manifest.read_text())['files'];archive={row['original']:row for row in rows}
for row in rows:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
resolved=[]
for path,digest in proof['native_source_sha256'].items():
 if Path(path).exists() and sha(path)==digest:actual=path
 else:
  assert path in archive and archive[path]['sha256']==digest,path;actual=archive[path]['snapshot']
 resolved.append(dict(original=path,evidence=actual,sha256=digest))
for path,digest in proof['evidence_sha256'].items():assert sha(path)==digest,path
for name in ['rtl-verification.json','full-engine-rtl-verification.json']:
 group=json.loads((w/name).read_text());assert group['passed']
 for row in group['rows']:
  for path,digest in row['evidence_sha256'].items():assert sha(path)==digest,path
for name,digest in [('goldengate-fpga-managed-stream-fabric-test',proof['native_generator_sha256']),('goldengate-simulator-rtl-test',proof['rtl_emitter_sha256'])]:
 path=str(r/'.local/goldengate-circt-tests'/name);assert archive[path]['sha256']==digest
report=dict(passed=True,archived_files=len(rows),resolved_native_sources=len(resolved),sources_using_archive=sum(x['original']!=x['evidence'] for x in resolved),source_resolution=resolved,checkpoint_sha256=sha(w/'verification.json'),producer_sha256=sha(__file__),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'archive-validation.json').write_text(json.dumps(report,indent=2)+'\n');print('Archived checkpoint validated:',len(rows),'files,',len(resolved),'native sources,',report['sources_using_archive'],'resolved through archive')
