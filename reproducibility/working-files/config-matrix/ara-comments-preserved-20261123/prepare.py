from pathlib import Path
import json,hashlib,subprocess,re
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();record=dict(status='running',profiles=[],input_sha256={str(Path(__file__)):D(Path(__file__))},scope='Correct source packaging to preserve original comments, especially synthesis/translate pragmas, using installed preprocessor --pp-comments. No source statement or original implementation may be changed. Earlier comment-stripped closure remains a prototype and is not an original-synthesis-source proof.',full_matrix_complete=False)
for mode,proofname in [('physical','ara-physical-source-profile-20261123/verification.json'),('verilator','ara-source-closure-audit-20261122/preprocess-verilator-verification.json')]:
 proof=base/proofname;j=load(proof);assert j['returncode']==0 and all(D(p)==h for p,h in j['input_sha256'].items());command=j['command'][:];command.insert(1,'--pp-comments');source=out/('AraBlackbox.full-'+mode+'.sv');record['input_sha256'][str(proof)]=D(proof)
 with source.open('w') as stdout,(out/(mode+'-preprocess.log')).open('w') as stderr:r=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr)
 assert r.returncode==0;text=source.read_text();assert 'translate_off' in text and 'translate_on' in text;assert b'/scratch/' not in source.read_bytes();masked=re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',lambda m:' '*len(m[0]),text,flags=re.S);names={'pad_functional_pd','pad_functional_pu'};blocks={};opened=None
 for m in re.finditer(r'\b(?:module\s+(?:(?:automatic|static)\s+)?([A-Za-z_$][\w$]*)|endmodule)\b',masked):
  if m[1]:assert opened is None;opened=(m[1],m.start())
  else:
   assert opened is not None;name,start=opened;assert name not in blocks;blocks[name]=(start,m.end());opened=None
 assert opened is None and names<=blocks.keys();outside=list(masked)
 for name in names:a,b=blocks[name];outside[a:b]=' '*(b-a)
 outside=''.join(outside);assert all(not re.search(r'\b'+n+r'\b',outside) for n in names)
 # Only two unreferenced library module declarations are blanked. All other
 # original code, comments, synthesis pragmas and physical clock/RAM branches
 # remain byte-exact relative to the comment-preserving preprocessor output.
 body=list(text)
 for name in names:
  a,b=blocks[name];body[a:b]=['\n' if c=='\n' else ' ' for c in text[a:b]]
 body=''.join(body)
 for name,(a,b) in blocks.items():
  if name not in names:assert body[a:b]==text[a:b]
 closed=out/('AraBlackbox.closed-'+mode+'.sv');closed.write_text(body);profile=dict(source_profile=mode,command=command,returncode=0,full_source=str(source),full_source_sha256=D(source),closed_source=str(closed),closed_source_sha256=D(closed),module_definitions=len(blocks),unchanged_other_module_bodies=len(blocks)-2,blanked_unreferenced_pad_definitions=sorted(names),translate_off_comments=len(re.findall(r'\btranslate_off\b',body)),translate_on_comments=len(re.findall(r'\btranslate_on\b',body)));record['profiles'].append(profile);(out/'preprocessing-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(mode,'comment-preserving source prepared',profile['translate_off_comments'],'translate_off',flush=True)
record['status']='prepared_both_original_Ara_profiles_with_synthesis_pragmas_and_comments_preserved';assert all(D(p)==h for p,h in record['input_sha256'].items());(out/'preprocessing-verification.json').write_text(json.dumps(record,indent=2)+'\n')
