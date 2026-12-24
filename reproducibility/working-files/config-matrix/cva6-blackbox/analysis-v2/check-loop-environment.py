from pathlib import Path
import importlib.util,json,hashlib
import xml.etree.ElementTree as ET
base=Path(__file__).resolve().parent

def load(path,name):
 spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
old=load(base.parent/'dependencies.py','old');new=load(base/'dependencies.py','new')
root=ET.Element('verilator_xml');net=ET.SubElement(root,'netlist');module=ET.SubElement(net,'module');types=ET.SubElement(net,'typetable')
for w in [1,8]:ET.SubElement(types,'basicdtype',id='w'+str(w),left=str(w-1),right='0')
for name,direction in [('a','input'),('out','output'),('tmp',None),('index',None)]:
 attrs=dict(name=name,dtype_id='w8')
 if direction:attrs['dir']=direction
 ET.SubElement(module,'var',attrs)
scope=ET.SubElement(ET.SubElement(module,'topscope'),'scope');always=ET.SubElement(scope,'always')
def ref(n):return ET.Element('varref',name=n,dtype_id='w8')
def const(n):return ET.Element('const',name=f"8'h{n:x}",dtype_id='w8')
def assign(parent,lhs,rhs):
 op=ET.SubElement(parent,'assign');op.extend([rhs,ref(lhs)]);return op
assign(always,'tmp',const(0));assign(always,'index',const(0));loop=ET.SubElement(always,'while')
for field in ['precondsp','condp','stmtsp','incsp']:ET.SubElement(loop,'begin',loop_field=field)
pre,cond,body,inc=list(loop);lt=ET.SubElement(cond,'lt',dtype_id='w1');lt.extend([ref('index'),const(4)])
assign(body,'tmp',ref('a'));add=ET.Element('add',dtype_id='w8');add.extend([ref('index'),const(1)]);assign(inc,'index',add);assign(always,'out',ref('tmp'))
path=base/'loop-environment.xml';ET.ElementTree(root).write(path,encoding='unicode')
results={}
for name,implementation in [('old',old),('new',new)]:
 analyzer=implementation.Analyzer(path);deps,blockers=analyzer.variable('out',0,8);results[name]=dict(inputs=sorted(deps),blockers=sorted(blockers))
assert results['old']=={'inputs':[],'blockers':[]},results
assert results['new']=={'inputs':['a'],'blockers':[]},results
record=dict(passed=True,negative_control=results['old'],corrected=results['new'],scope='Static loop body invalidates a previously constant temporary and its value is read after the loop. Old analyzer incorrectly folds the output to zero; corrected environment follows input a.',sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [path,base/'dependencies.py',Path(__file__)]})
(base/'loop-environment-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record)
