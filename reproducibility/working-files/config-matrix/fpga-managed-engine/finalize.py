from pathlib import Path
import datetime,hashlib,json,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-engine';src=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
history=json.loads((w/'validated-before-symbol-check/manifest.json').read_text())
def validate(path,digest):
 p=Path(path)
 if p.exists() and sha(p)==digest:return str(p)
 for row in history:
  if row['original']==path and row['sha256']==digest and sha(row['snapshot'])==digest:return row['snapshot']
 raise AssertionError(('changed evidence',path,digest))
build=json.loads((w/'build-status.json').read_text());assert build['returncode']==0 and build['unchanged_during_build'];assert json.loads((w/'ctest-status.json').read_text())['returncode']==0
for path,digest in build['source_sha256'].items():assert sha(path)==digest
headers=json.loads((w/'header-verification.json').read_text());rtl=json.loads((w/'rtl-pressure-verification.json').read_text());replay=json.loads((w/'symbol-check-replay-verification.json').read_text());assert headers['passed'] and rtl['passed'] and replay['passed'];resolved=[]
for row in headers['rows']+rtl['rows']:
 for path,digest in row['evidence_sha256'].items():resolved.append(dict(original=path,evidence=validate(path,digest),sha256=digest))
for row in replay['rows']:
 for product in row['products']:assert sha(product['previous'])==sha(product['replay'])==product['sha256']
assert sha(r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-engine-test')==replay['generator_sha256'];assert sha(w/'build-status.json')==replay['build_receipt_sha256']
coverage={key:sum(row['coverage'][key] for row in rtl['rows']) for key in ['cycles','checks','words','aw','b','mmio_writes','mmio_reads']}
generator=r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-engine-test';emitter=r/'.local/goldengate-circt-tests/goldengate-simulator-rtl-test';epoch=w/'epochs'/sha(generator);epoch.mkdir(parents=True,exist_ok=False);files=[]
sourcePaths=[p for p in src.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.md','.cmake'] or p.name=='CMakeLists.txt')]
for p in sourcePaths+[w/n for n in ['build.py','check-headers.py','check-engine-rtl.py','check-engine-rtl-pressure.py','replay-valid-products.py']]+[generator,emitter]:
 dest=epoch/'files'/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);digest=sha(p);assert sha(dest)==digest;files.append(dict(original=str(p),snapshot=str(dest),sha256=digest,bytes=p.stat().st_size))
(epoch/'manifest.json').write_text(json.dumps(dict(scope='Final native compiler source tree, component test/emitter binaries and verification producers. Runtime-before-symbol-check source/binary snapshots remain separately preserved.',files=files),indent=2)+'\n')
cc=r/'sims/firesim/sim/midas/src/main/cc';drivers=[cc/'bridges/fpga_managed_stream.h',cc/'bridges/cpu_managed_stream.h',cc/'core/stream_engine.h']
proof=dict(passed=True,scope='Ordered FPGA-managed controllers/queues, combined seven-word-per-stream bank, shared real MCRFile, active-top source binding, global bank allocation and driver constructors. Source/native RTL uses explicit pre-buffer per-stream AXI seams. Production automatic catalog/platform attachment and physical arbitration/ID indexing/CDC remain incomplete.',native_source_sha256=build['source_sha256'],driver_declaration_sha256={str(p):sha(p) for p in drivers},unit_tests=3,engine_atomic_negatives=18,driver_header_cases=4,driver_stream_descriptors=8,rtl_cases=2,rtl_coverage=coverage,metadata_limits={x['label']:x['coverage']['max_outstanding'] for x in rtl['rows']},symbol_check_byte_identical_products=sum(len(x['products']) for x in replay['rows']),source_executable_archive=str(epoch/'manifest.json'),source_executable_archive_sha256=sha(epoch/'manifest.json'),resolved_evidence=resolved,full_platform_engine_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,limitations=['Controller AXI buffers/xbar, physical ID indexing and platform CDC are outside these RTL comparisons.','Bridge ports in the attachment fixture are explicit pass-through stimuli; production discovery/selection of raw bridge sources is pending.','Two-state Verilator startup and explicit resets; selected legal traffic, not arbitrary-initial-state or formal whole-platform equivalence.','Source header base0x1000 is explicitly rebased by local word offsets into the real native allocation; it is not a Vitis global mapping.'],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
evidence=[w/n for n in ['build-status.json','ctest-status.json','ctest-detail.log','header-verification.json','rtl-pressure-verification.json','symbol-check-replay-verification.json','validated-before-symbol-check/manifest.json']];proof['evidence_sha256']={str(p):sha(p) for p in evidence};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Verified engine checkpoint',coverage,'source files',len(sourcePaths),'archive',epoch)
