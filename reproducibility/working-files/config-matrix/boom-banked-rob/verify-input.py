from pathlib import Path
import json,re,hashlib
b=Path('.local/config-matrix');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
new=next(p for p in (b/'boom-banked-rob-native/inputs').glob('*/result.json') if json.loads(p.read_text())['target']=='chipyard.LargeBoomV4Config');old=b/'baseline-cached-u250/inputs/f6d1bbbb9b4e9bbea657923528b5aaeaf99d13784b9bd706887d21d0c827ec67/result.json'
def modules(p):
 text=(p.parent/'FireSim.fir').read_text();marks=list(re.finditer(r'^  (?:extmodule|module) (\S+) :',text,re.M));return {m.group(1):re.sub(r' @\[[^\n]*\]','',text[m.start():marks[i+1].start() if i+1<len(marks) else len(text)]).strip() for i,m in enumerate(marks)}
a=modules(old);z=modules(new);assert a.keys()==z.keys();changed={n for n in a if a[n]!=z[n]};print('changed modules',sorted(changed),flush=True)
assert changed=={'IssueUnitBanked'},changed
bank=z['IssueUnitBanked'];children=re.findall(r'inst (col_\d+) of ',bank);assert len(children)==3
for child in children:
 for signal in ['rob_head','rob_pnr_idx']:assert 'connect '+child+'.io.'+signal+', io.'+signal in bank
strip_new=re.sub(r'(?m)^\s*connect col_\d+\.io\.(?:rob_head|rob_pnr_idx), io\.(?:rob_head|rob_pnr_idx)\n','',bank)
# Normalize blank lines only after removing the six intentional connections.
norm=lambda text:'\n'.join(line for line in text.splitlines() if line.strip())
assert norm(strip_new)==norm(a['IssueUnitBanked']),'Additional banked issue logic changed'
d={'target':'chipyard.LargeBoomV4Config','elaboration_receipt':str(new.resolve()),'elaboration_receipt_sha256':sha(new),'original_receipt':str(old.resolve()),'original_receipt_sha256':sha(old),'unchanged_modules':len(a)-1,'changed_modules':sorted(changed),'banked_children':len(children),'added_connections':len(children)*2,'other_banked_logic_unchanged':True,'source_sha256':sha(Path('generators/boom/src/main/scala/v4/exu/issue-units/issue-unit-banked.scala')),'native_compile_complete':False}
(b/'boom-banked-rob/input-verification.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2))
