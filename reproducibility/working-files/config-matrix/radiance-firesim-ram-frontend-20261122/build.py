from pathlib import Path
import json,hashlib,zipfile,os,tempfile
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;parent=base/'radiance-tensor-abi-frontend-20261122';source=base/'radiance-firesim-ram-guard-20261122/VX_dp_ram.sv';original=root/'generators/radiance/src/main/resources/vsrc/vortex/hw/rtl/libs/VX_dp_ram.sv';entry='vsrc/vortex/hw/rtl/libs/VX_dp_ram.sv';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());jar=parent/'frontend.jar';final=out/'frontend.jar';assert not final.exists();pins={str(p):D(p) for p in [Path(__file__),jar,parent/'frontend-build.json',parent/'inventory.json',source,original,base/'radiance-firesim-ram-guard-20261122/source-change.json']};fd,tmp=tempfile.mkstemp(dir=out,suffix='.jar.tmp');os.close(fd);tmp=Path(tmp)
try:
 with zipfile.ZipFile(jar) as old,zipfile.ZipFile(tmp,'w') as new:
  assert old.read(entry)==original.read_bytes()
  for info in old.infolist():new.writestr(info,source.read_bytes() if info.filename==entry else old.read(info.filename))
 with zipfile.ZipFile(jar) as old,zipfile.ZipFile(tmp) as new:
  assert old.namelist()==new.namelist() and new.read(entry)==source.read_bytes()
  for name in old.namelist():
   if name!=entry:assert old.read(name)==new.read(name),name
 os.link(tmp,final)
finally:tmp.unlink(missing_ok=True)
assert all(D(p)==h for p,h in pins.items());record={'status':'built_isolated_missing_FireSim_RAM_guard_frontend','base':str(jar),'base_sha256':D(jar),'frontend':str(final),'frontend_sha256':D(final),'only_resource_entry_changed':entry,'input_sha256':pins,'all_classes_and_other_resources_byte_identical':True,'scope':'Existing precision-named tensor frontend with exactly one original SV resource changed by two missing FIRESIM guard directives. Entire class set and every other resource remain byte-identical. Requires existing FIRESIM resource compilation profile. Native/source-fidelity/SDK/full consumer/behavior proof remain separate.','full_matrix_complete':False};(out/'frontend-build.json').write_text(json.dumps(record,indent=2)+'\n');j=load(parent/'inventory.json');j.update(frontend=str(final),frontend_sha256=D(final),ram_guard_parent_inventory={'path':str(parent/'inventory.json'),'sha256':D(parent/'inventory.json')});j['sources'].update({str(p.relative_to(root)):D(p) for p in [source,Path(__file__)]});j['frontend_layer_evidence'].update({str(out/'frontend-build.json'):D(out/'frontend-build.json')});(out/'inventory.json').write_text(json.dumps(j,indent=2)+'\n');print(record['status'],record['frontend_sha256'],flush=True)
