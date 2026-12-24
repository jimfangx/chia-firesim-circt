from retry import *
import re
base=LOCAL/'cva6-blackbox'
stock=base/'stock'
analysis=base/'analysis-v2'
for size in (4,8):
 work=D/f'cva{size}'
 probe=work/'fame-probe'
 probe.mkdir(exist_ok=True,parents=True)
 contract=read(stock/'typed-contract.json')
 fir=(stock/'fame-probe/probe.fir').read_text()
 for p in contract['modules'][0]['parameters']:
  if p['name'] in ('CACHE_REG_SZ_0','EXEC_REG_SZ_0'):
   value=str(int(p['value'])-((16-size)<<30))
   fir=fir.replace('parameter '+p['name']+' = '+p['value'],'parameter '+p['name']+' = '+value)
   p.update(value=value,firrtl_type='ui40')
 write(work/'typed-contract.json',contract)
 (probe/'probe.fir').write_text(fir)
 subprocess.run([base/'emit-fame-probe',probe/'probe.fir',stock/'fame-probe/probe.anno.json',work/'typed-contract.json',probe/'native'],check=True,cwd=ROOT)
 for name in ['check-stock-parameters.py','check-stock-synthesis.py']:
  s=(analysis/name).read_text().replace("base=Path(__file__).resolve().parent;work=base.parent/'stock'",f"base=Path({str(analysis)!r});work=Path({str(work)!r})")
  (work/name).write_text(s)
 s=(stock/'check-fame-rtl.py').read_text().replace("work=root/'.local/config-matrix/cva6-blackbox/stock'",f"work=Path({str(work)!r})").replace("work.parent/'rtl-sensitivity/tb.sv'",f"Path({str(base/'rtl-sensitivity/tb.sv')!r})")
 (work/'compare.py').write_text(s)
