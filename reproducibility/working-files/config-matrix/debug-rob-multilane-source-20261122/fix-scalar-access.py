from pathlib import Path
import shutil
p=Path(__file__).resolve().parent
shutil.copy2(p/'verification.json',p/'verification-scalar-access-failure.json')
s=(p/'prepare.py').read_text();old="for i,w in enumerate(reqWidths):code+=f'case {i}:for(unsigned j=0;j<{(w+31)//32};j++)dut.request_{i}[j]=data[j];break;\\n'";assert old in s
new="for i,w in enumerate(reqWidths):\n  if w<=64:code+=f'case {i}:dut.request_{i}=uint64_t(data[0])|(uint64_t(data[1])<<32);break;\\n'\n  else:code+=f'case {i}:for(unsigned j=0;j<{(w+31)//32};j++)dut.request_{i}[j]=data[j];break;\\n'";s=s.replace(old,new);(p/'prepare.py').write_text(s)
