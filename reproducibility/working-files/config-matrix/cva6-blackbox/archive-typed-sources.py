from pathlib import Path
import hashlib,json,tarfile,io
root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';cpp=root/'sims/firesim/sim/goldengate-circt';epoch=work/'epochs/7c84ccf9d87498638c88c27e5b6744604e53007ef8e90a29e580f53bd8289f21';manifest=json.loads((epoch/'build-status.json').read_text())['source_sha256'];contents={}
for name,expected in manifest.items():
 data=(cpp/name).read_bytes()
 if hashlib.sha256(data).hexdigest()!=expected:
  s=data.decode()
  if name=='tools/goldengate.cpp':
   s=s.replace('  } else if (compileBaseline) {\n    std::string error;\n    if (failed(goldengate::installKnownExternalDependencyContracts(circuit, error)))\n      return fail("known external module dependencies: " + error);\n','')
   # The removed block includes the previous if's closing brace.
   s=s.replace('return fail("external module dependencies: " + error);\n  }','return fail("external module dependencies: " + error);\n  }')
  elif name=='include/goldengate/ExternalModuleDependencies.h':
   s=s.replace('// Install only catalogue records whose source and complete signature match.\n// Unknown sources or parameterizations retain unresolved-blackbox analysis.\nmlir::LogicalResult installKnownExternalDependencyContracts(\n    circt::firrtl::CircuitOp circuit, std::string &error);\n','')
  elif name=='test/Analysis/ExternalModuleDependenciesTest.cpp':
   begin=s.index('  for (auto defname : {"Opaque", "CVA6CoreBlackbox"}) {');end=s.index('  for(auto &row:analyze(model))',begin);s=s[:begin]+s[end:]
  elif name=='lib/Analysis/ExternalModuleDependencies.cpp':
   s=s.replace('#include "goldengate/KnownExternalModuleDependencies.h"\n','')
   s=s[:s.index('} // namespace\n\nLogicalResult goldengate::installExternalDependencyContracts(')]
   s=s.replace('namespace {\nusing namespace goldengate;\nLogicalResult install(CircuitOp circuit, llvm::StringRef contents,\n                      std::string &error, bool knownOnly) {','LogicalResult goldengate::installExternalDependencyContracts(\n    CircuitOp circuit, llvm::StringRef filename, std::string &error) {')
   s=s.replace('  auto parsed = llvm::json::parse(contents);','  auto file = llvm::MemoryBuffer::getFile(filename);\n  if (!file) return reject("cannot read external dependency contracts");\n  auto parsed = llvm::json::parse((*file)->getBuffer());')
   s=s.replace('  if (!raw) {\n    if (knownOnly) return success();\n    return reject("external dependency contracts need retained source annotations");\n  }','  if (!raw) return reject("external dependency contracts need retained source annotations");')
   s=s.replace('      std::set<std::string> sources;','      found = true;\n      if (!matched.insert(external.getOperation()).second || external->hasAttr(externalDependencyAttribute))\n        return reject("external dependency contract is repeated");\n      std::set<std::string> sources;')
   s=s.replace('      if (sources.size() != 1) {\n        if (knownOnly) continue;\n        return reject("external dependency contract needs one retained source path");\n      }','      if (sources.size() != 1) return reject("external dependency contract needs one retained source path");')
   s=s.replace('      if (!source) {\n        if (knownOnly) continue;\n        return reject("external dependency source file cannot be read");\n      }','      if (!source) return reject("external dependency source file cannot be read");')
   s=s.replace('      if (llvm::toHex(hash.final(), true) != *digest) {\n        if (knownOnly) continue;\n        return reject("external dependency contract source SHA256 differs");\n      }\n      found = true;\n      if (!matched.insert(external.getOperation()).second || external->hasAttr(externalDependencyAttribute))\n        return reject("external dependency contract is repeated");','      if (llvm::toHex(hash.final(), true) != *digest)\n        return reject("external dependency contract source SHA256 differs");')
   s=s.replace('    if (!found && !knownOnly)','    if (!found)')
  else:raise AssertionError(name)
  data=s.encode()
  reconstructed=epoch/'reconstructed'/name;reconstructed.parent.mkdir(parents=True,exist_ok=True);reconstructed.write_bytes(data)
  assert hashlib.sha256(data).hexdigest()==expected,(name,hashlib.sha256(data).hexdigest(),expected)
 contents[name]=data
archive=epoch/'verified-sources.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for name,data in sorted(contents.items()):
  info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;tar.addfile(info,io.BytesIO(data))
record=dict(passed=True,files=len(contents),bytes=sum(map(len,contents.values())),source_sha256=manifest,archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),scope='Lossless source snapshot of every C++/header digest recorded for compiler7c84ccf9. Four files reconstructed by reversing the subsequent builtin-catalogue patch; every reconstructed byte sequence matches the prior build manifest SHA256.')
(epoch/'source-archive.json').write_text(json.dumps(record,indent=2)+'\n');print('PASS source archive',len(contents),'files')
