from pathlib import Path
import json,hashlib,datetime
w=Path('.local/config-matrix/fpga-managed-routing');proof=json.loads((w/'verification.json').read_text());archive=Path(proof['source_executable_archive']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();assert sha(archive)==proof['source_executable_archive_sha256'];manifest=json.loads(archive.read_text());rows=manifest['files']+manifest['reused_source_files']
for row in rows:assert sha(row['snapshot'])==row['sha256'],row['snapshot']
for row in manifest['linked_objects']:assert sha(row['path'])==row['sha256'],row['path']
(w/'archive-validation.json').write_text(json.dumps(dict(passed=True,archive=str(archive),archive_sha256=sha(archive),verified_snapshot_files=len(rows),verified_linked_objects=len(manifest['linked_objects']),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');print('Archive validated',len(rows),'source/evidence/binary snapshots and',len(manifest['linked_objects']),'linked objects',flush=True)
