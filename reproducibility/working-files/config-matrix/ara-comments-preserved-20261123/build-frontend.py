from pathlib import Path
import json,hashlib,zipfile,tempfile,os
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;parent=base/'radiance-firesim-ram-frontend-20261122';load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as stream:
  for b in iter(lambda:stream.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
j=load(parent/'inventory.json');jar=Path(j['frontend']);assert D(jar)==j['frontend_sha256'];b=load(out/'bundle-verification.json');assert b['status']=='prepared_exact_original_dual_profile_bundle_preserving_source_pragmas' and all(D(p)==h for p,h in b['input_sha256'].items());bundle=Path(b['bundle']);assert D(bundle)==b['bundle_sha256'];original=root/'generators/ara/src/main/resources/ara/vsrc/AraBlackbox.sv';entry='ara/vsrc/AraBlackbox.sv';final=out/'frontend.jar';assert not final.exists();pins={str(p):D(p) for p in [Path(__file__),jar,parent/'inventory.json',parent/'frontend-build.json',out/'bundle-verification.json',bundle,original,root/'generators/ara/ara/Bender.lock']};fd,tmp=tempfile.mkstemp(dir=out,suffix='.jar.tmp');os.close(fd);tmp=Path(tmp);classes=resources=0
try:
 with zipfile.ZipFile(jar) as old,zipfile.ZipFile(tmp,'w') as new:
  assert len(old.namelist())==len(set(old.namelist()));assert old.read(entry)==original.read_bytes()
  for info in old.infolist():new.writestr(info,bundle.read_bytes() if info.filename==entry else old.read(info.filename))
 with zipfile.ZipFile(jar) as old,zipfile.ZipFile(tmp) as new:
  assert old.namelist()==new.namelist() and new.read(entry)==bundle.read_bytes()
  for name in old.namelist():
   if name==entry:continue
   assert old.read(name)==new.read(name),name
   if name.endswith('.class'):classes+=1
   else:resources+=1
 os.link(tmp,final)
finally:tmp.unlink(missing_ok=True)
assert all(D(p)==h for p,h in pins.items());record=dict(status='built_isolated_complete_original_Ara_resource_frontend',base=str(jar),base_sha256=D(jar),frontend=str(final),frontend_sha256=D(final),only_resource_entry_changed=entry,input_sha256=pins,byte_identical_classes=classes,byte_identical_other_resources=resources,scope='FireSim-only isolated frontend. Every original JVM class and every other resource remains byte-identical; replace only original AraBlackbox resource entry with complete dual-profile source closure. Canonical original Ara Scala/SV and base frontend remain unchanged. Original comments, synthesis pragmas, clock gates, memories, widths, parameters and implementations retained; original physical and simulation profiles preserved separately. Native dependency catalog/source/input fidelity/SDK/RTL/runtime/platform/option checks remain separate.',full_matrix_complete=False);(out/'frontend-build.json').write_text(json.dumps(record,indent=2)+'\n');j.update(frontend=str(final),frontend_sha256=D(final),ara_resource_parent_inventory={'path':str(parent/'inventory.json'),'sha256':D(parent/'inventory.json')});j['sources'].update({str(p.relative_to(root)):D(p) for p in [bundle,Path(__file__),out/'prepare-bundle.py']});j['frontend_layer_evidence'].update({str(out/'frontend-build.json'):D(out/'frontend-build.json'),str(out/'bundle-verification.json'):D(out/'bundle-verification.json')});j['scope']+=' Isolated complete original Ara source resource closure with both physical and VERILATOR implementations; all original classes and other resources unchanged. Requires matching source-bound native dependency catalog; each actual matrix cell requires full verification.';(out/'inventory.json').write_text(json.dumps(j,indent=2)+'\n');print(record['status'],record['frontend_sha256'],classes,'unchanged classes',resources,'unchanged other resources',flush=True)
