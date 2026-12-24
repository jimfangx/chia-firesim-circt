from pathlib import Path
import json,hashlib,subprocess,re,collections
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';parent=base/'ara-source-closure-audit-20261122';out=Path(__file__).resolve().parent;D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());old=load(parent/'preprocess-verilator-verification.json');assert old['returncode']==0 and all(D(p)==h for p,h in old['input_sha256'].items());cmd=old['command'][:];cmd.insert(1,'-UVERILATOR');target=out/'AraBlackbox.closed-physical-original-assert-flags-v2.sv';pins={str(p):D(p) for p in [Path(__file__),parent/'preprocess-verilator-verification.json',parent/'AraBlackbox.closed-verilator.sv',root/'generators/ara/ara/hardware/Makefile']};pins.update(old['input_sha256'])
with target.open('w') as stdout,(out/'preprocess-v2.log').open('w') as stderr:r=subprocess.run(cmd,cwd=root,stdout=stdout,stderr=stderr)
assert r.returncode==0;assert all(D(p)==h for p,h in pins.items())
def blocks(text):
 masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:' '*len(m[0]),text,flags=re.S);result={};opened=None
 for m in re.finditer(r'\b(?:(module|package)\s+(?:(?:automatic|static)\s+)?([A-Za-z_$][\w$]*)|(endmodule|endpackage))\b',masked):
  if m[1]:assert opened is None;opened=(m[1],m[2],m.start())
  else:
   assert opened is not None;kind,name,start=opened;assert m[3]==('endmodule' if kind=='module' else 'endpackage');assert name not in result;result[name]=(kind,text[start:m.end()]);opened=None
 assert opened is None;return result
left=blocks((parent/'AraBlackbox.closed-verilator.sv').read_text());right=blocks(target.read_text());same=[];different=[];only_verilator=sorted(set(left)-set(right));only_physical=sorted(set(right)-set(left))
for name in sorted(set(left)&set(right)):
 assert left[name][0]==right[name][0]
 # Preprocessor branch spacing is not a hardware statement. Preserve literal
 # strings while ignoring only comments and lexical whitespace for comparison.
 def tokens(s):return re.findall(r'"(?:\\.|[^"\\])*"|(?:/\*.*?\*/|//[^\n]*)|[A-Za-z_$][\w$]*|\d+\x27[sS]?[bBoOdDhH][0-9a-fA-F_xXzZ?]+|<<<|>>>|<<=|>>=|===|!==|==\?|!=\?|\|->|\|=>|\+\+|--|\*\*|&&|\|\||==|!=|<=|>=|<<|>>|\+=|-=|\*=|/=|%=|&=|\|=|\^=|~&|~\||~\^|\^~|::|\+:|-:|->|=>|\*>|\S',s,flags=re.S)
 def clean(s):return [t for t in tokens(s) if not t.startswith(('//','/*'))]
 if clean(left[name][1])==clean(right[name][1]):same.append(name)
 else:different.append(name);(out/(name+'.verilator.sv')).write_text(left[name][1]);(out/(name+'.physical.sv')).write_text(right[name][1])
record=dict(status='compared_original_Ara_Verilator_and_physical_preprocessor_profiles',input_sha256=pins,command=cmd,returncode=r.returncode,physical_source_sha256=D(target),Verilator_declarations=len(left),physical_declarations=len(right),only_verilator_declarations=only_verilator,only_physical_declarations=only_physical,identical_lexical_hardware_bodies=same,different_declarations=different,scope='Complete original locked Ara source/filelist and original library assertion-disable flag. Undefine tool VERILATOR macro for physical synthesis view. Compare every module/package token sequence while preserving literals and operators; ignore only comments/whitespace. Differences are retained as separate exact original source bodies, never silently admitted. No combinational contract, native compilation or source substitution inferred.',full_matrix_complete=False);(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],'same',len(same),'different',different,'only Verilator',only_verilator,'only physical',only_physical,flush=True)
