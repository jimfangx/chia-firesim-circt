"""Conservative hierarchical two-state RTL transition contracts from Verilator XML.

No statement/expression is discarded because it looks like debug logic. Child
outputs are independent symbolic cut points; *all old child inputs* are compared.
State is compared through the transitive old output/child-input/next-state cone.
Unsupported syntax, ambiguous drivers and undriven functional cones reject.
This is a reference analyzer, never a replacement target or matrix compiler.
"""
import xml.etree.ElementTree as ET
from collections import defaultdict

class Unsupported(RuntimeError):pass

def parse_int(text):
 text=text.replace('_','').lower()
 if text.startswith('-'):return -parse_int(text[1:])
 if "'" not in text:return int(text,10)
 width,tail=text.split("'",1);tail=tail.lstrip('s');base=tail[0];digits=tail[1:]
 if any(c in digits for c in 'xz?'):raise Unsupported('four-state literal in transition expression: '+text)
 return int(digits,{'h':16,'d':10,'b':2,'o':8}[base])

class Types:
 def __init__(self,nodes):self.nodes={n.get('id'):n for n in nodes};self.cache={}
 def get(self,key):
  if key is None:return None
  if key in self.cache:return self.cache[key]
  n=self.nodes[key];attrs=tuple(sorted((k,v) for k,v in n.attrib.items() if k not in ['loc','id','sub_dtype_id']))
  if n.tag=='basicdtype':
   # Verilator uses both implicit scalar and explicit [0:0] spellings.
   attrs=dict(attrs);attrs.setdefault('left','0');attrs.setdefault('right','0');attrs=tuple(sorted(attrs.items()));value=(n.tag,attrs)
  elif n.tag in ['packarraydtype','unpackarraydtype']:
   rng=n.find('range');assert rng is not None
   value=(n.tag,attrs,self.get(n.get('sub_dtype_id')),tuple(parse_int(c.get('name')) for c in rng))
  elif n.tag=='voiddtype':value=('void',)
  else:raise Unsupported('unsupported dtype '+n.tag)
  self.cache[key]=value;return value
 @staticmethod
 def width(t):
  if t[0]=='basicdtype':a=dict(t[1]);return abs(int(a['left'])-int(a['right']))+1
  if t[0]=='packarraydtype':return Types.width(t[2])*(abs(t[3][0]-t[3][1])+1)
  raise Unsupported('not a packed bitvector '+str(t))

def load_xml(path,selected=None,skeletons=None):
 modules={};ports={};types=None;counts={}
 for _,n in ET.iterparse(path,events=['end']):
  if n.tag=='module':
   name=n.get('name');orig=n.get('origName',name)
   if skeletons is not None:skeletons[name]=Skeleton(n)
   ports[name]={v.get('name'):(v.get('dir'),v.get('dtype_id')) for v in n.findall('var') if v.get('dir')}
   if selected is None or orig in selected:
    if orig in modules:raise Unsupported('multiple specialized definitions for selected module '+orig)
    modules[orig]=n
   else:n.clear()
   counts[name]=orig
  elif n.tag=='typetable':types=Types([ET.fromstring(ET.tostring(v)) for v in n]);n.clear()
 if types is None:raise Unsupported('missing typetable')
 return modules,ports,types,counts

class Pool:
 def __init__(self):self.index={};self.nodes=[]
 def node(self,op,t,attrs=(),kids=()):
  key=(op,t,tuple(attrs),tuple(kids))
  if key not in self.index:self.index[key]=len(self.nodes);self.nodes.append(key)
  return self.index[key]
 def const(self,t,value):return self.node('const',t,(int(value)&((1<<Types.width(t))-1),))
 def value(self,x):return self.nodes[x][2][0] if self.nodes[x][0]=='const' else None
 def ite(self,g,a,b):
  if a==b:return a
  c=self.value(g)
  if c is not None:return a if c else b
  if self.nodes[a][1]!=self.nodes[b][1]:raise Unsupported('conditional type mismatch')
  return self.node('cond',self.nodes[a][1],(),(g,a,b))
 def bitcast(self,x,t):
  original=self.nodes[x][1]
  if original==t:return x
  if Types.width(original)!=Types.width(t):raise Unsupported('implicit width conversion requires explicit XML sizing')
  if self.value(x) is not None:return self.const(t,self.value(x))
  if self.nodes[x][0]=='bitcast':return self.bitcast(self.nodes[x][3][0],t)
  return self.node('bitcast',t,(),(x,))
 def project(self,x,lsb,width,t):
  op,ty,attrs,kids=self.nodes[x]
  if lsb<0 or width<1 or lsb+width>Types.width(ty):raise Unsupported('invalid packed slice')
  if lsb==0 and width==Types.width(ty) and t==ty:return x
  if op=='const':return self.const(t,attrs[0]>>lsb)
  if op=='cond':return self.ite(kids[0],self.project(kids[1],lsb,width,t),self.project(kids[2],lsb,width,t))
  if op in ['and','or','xor','not']:
   return self.node(op,t,attrs,tuple(self.project(k,lsb,width,t) for k in kids))
  if op=='slice':return self.project(kids[0],attrs[0]+lsb,width,t)
  if op=='bitcast':return self.project(kids[0],lsb,width,t)
  # Other projections stay exact symbolic operations, with their result type.
  return self.node('slice',t,(lsb,width),(x,))
 def reachable(self,roots):
  seen=set();todo=list(roots)
  while todo:
   x=todo.pop()
   if x in seen:continue
   seen.add(x);todo.extend(self.nodes[x][3])
  return seen
 def explain(self,x,depth=3):
  op,t,a,k=self.nodes[x]
  return {'op':op,'type':t,'attrs':a,'kids':[self.explain(y,depth-1) for y in k] if depth else list(k)}

EXPRS={'add','sub','mul','div','divs','moddiv','moddivs','and','or','xor','xnor','not','negate','lognot','logand','logor','eq','neq','eqcase','neqcase','gt','gte','lt','lte','gts','gtes','lts','ltes','shiftl','shiftr','shiftrs','redand','redor','redxor','extend','extends','replicate','concat','arraysel','wordsel','cast','signed','unsigned','pow','pows'}

class Contract:
 def __init__(self,module,ports,types,pool,label,constants=None):
  self.m=module;self.ports=ports;self.types=types;self.pool=pool;self.label=label;self.constants=constants
  self.vars={v.get('name'):v for v in module.findall('var')};self.defs={};self.states={};self.initial={};self.next={};self.cells={};self.cell_inputs={};self.memo={};self.active=set();self.actions=defaultdict(list);self.true=pool.const(self.bit(),1)
  if len(self.vars)!=len(module.findall('var')):raise Unsupported('duplicate global variable')
  # Discover persistent registers before resolving any combinational expression.
  writers=defaultdict(set)
  for process,block in enumerate(module.findall('always')):
   sent=block.find('sentree')
   if sent is None or not len(sent) or any(s.get('edgeType') not in ['POS','NEG'] for s in sent):raise Unsupported('unsupported event-controlled process')
   locals_={v.get('name') for v in block.iter('var')}
   for a in block.iter():
    if a.tag in ['assigndly','assign']:
     name=self.base(a[1])
     if a.tag=='assigndly' or name not in locals_:
      if name not in self.vars:raise Unsupported('nonblocking/local state is not supported: '+name)
      writers[name].add(process)
      if len(writers[name])!=1:raise Unsupported('multiple processes drive '+name)
      self.states[name]=self.ty(self.vars[name])
  # Instances and continuous wires provide exact independent drivers.
  for node in module:
   if node.tag=='instance':
    name=node.get('name');definition=node.get('defName');connections={p.get('name'):p for p in node}
    if name in self.cells or len(connections)!=len(node):raise Unsupported('duplicate cell/port '+name)
    self.cells[name]=(definition,connections)
    decls=ports.get(definition)
    if decls is None:raise Unsupported('missing child module '+str(definition))
    for pname,p in connections.items():
     if p.tag!='port' or len(p)!=1:raise Unsupported('unsupported cell connection')
     direction,tid=decls[pname]
     if p.get('direction') not in [None,{'input':'in','output':'out'}.get(direction)]:raise Unsupported('cell direction mismatch')
     if direction=='output':self.drive(p[0],('cell',name,pname,types.get(tid)))
     elif direction=='input':self.cell_inputs[(name,pname)]=p[0]
     else:raise Unsupported('unsupported bidirectional cell port')
   elif node.tag=='contassign':
    if len(node)!=2:raise Unsupported('bad continuous assignment')
    self.drive(node[1],('xml',node[0]))
   elif node.tag not in ['var','always','initial']:raise Unsupported('unsupported module statement '+node.tag)
  for name,var in self.vars.items():
   if len(var) and (len(var)!=1 or var[0].tag!='const'):raise Unsupported('unsupported declaration initializer')
   if name in self.states and len(var):self.initial[name]=self.expr(var[0],{})
  for node in module.findall('initial'):
   actions=list(node)
   if len(actions)==1 and actions[0].tag=='begin':actions=list(actions[0])
   for a in actions:
    if a.tag!='assign' or len(a)!=2 or a[1].tag!='varref':raise Unsupported('unsupported initializer')
    if any(x.tag=='varref' for x in a[0].iter()):raise Unsupported('nonconstant initializer')
    name=a[1].get('name');value=self.expr(a[0],{})
    if name in self.initial and self.initial[name]!=value:raise Unsupported('inconsistent initializers '+name)
    self.initial[name]=value
    if name not in self.states:self.drive(a[1],('node',value))
  for block in module.findall('always'):
   events=tuple((s.get('edgeType'),self.expr(s[0],{})) for s in block.find('sentree'))
   self.walk([x for x in block if x.tag!='sentree'],{},(),events,set())
  for name,actions in self.actions.items():
   eventsets={e for e,_,_,_ in actions}
   if len(eventsets)!=1:raise Unsupported('multiple event domains drive '+name)
   value=self.state(name)
   for _,guards,lhs,rhs in actions:
    candidate=self.write(value,lhs,rhs)
    for g,positive in reversed(guards):candidate=self.pool.ite(g,candidate,value) if positive else self.pool.ite(g,value,candidate)
    value=candidate
   self.next[name]=(next(iter(eventsets)),value)
 def bit(self):return ('basicdtype',(('left','0'),('name','logic'),('right','0')))
 def ty(self,node):return self.types.get(node.get('dtype_id'))
 def base(self,node):
  if node.tag=='varref':return node.get('name')
  if node.tag in ['sel','arraysel','wordsel']:return self.base(node[0])
  raise Unsupported('unsupported assignment destination '+node.tag)
 def drive(self,lhs,provider):
  if lhs.tag!='varref':raise Unsupported('partial continuous/cell driver: '+lhs.tag)
  name=lhs.get('name')
  if name not in self.vars or self.vars[name].get('dir')=='input':raise Unsupported('driver does not target an internal/output net '+str(name))
  if name in self.defs or name in self.states:raise Unsupported('multiple/noncombinational drivers for '+name)
  self.defs[name]=provider
 def state(self,name):return self.pool.node('state',self.states[name],(self.label,name))
 def resolve(self,name):
  if name in self.memo:return self.memo[name]
  if name in self.states:return self.state(name)
  if name in self.active:raise Unsupported('combinational cycle '+name)
  if name not in self.vars:raise Unsupported('unresolved lexical variable '+name)
  self.active.add(name);v=self.vars[name];t=self.ty(v)
  if v.get('dir')=='input':result=self.pool.node('input',t,(self.label,name))
  elif name in self.defs:
   p=self.defs[name]
   if p[0]=='xml':result=self.expr(p[1],{})
   elif p[0]=='node':result=p[1]
   else:
    value=self.constants.for_cell(self.m.get('name'),p[1],p[2]) if self.constants else None
    result=self.pool.const(p[3],value) if value is not None else self.pool.node('cellout',p[3],(self.label,p[1],p[2]))
  elif len(v)==1 and v[0].tag=='const':result=self.expr(v[0],{})
  else:result=self.pool.node('undriven',t,(self.label,name))
  result=self.pool.bitcast(result,t)
  self.active.remove(name);self.memo[name]=result;return result
 def expr(self,n,env):
  t=self.ty(n)
  if n.tag=='varref':
   if set(n.attrib)-{'loc','name','dtype_id'}:raise Unsupported('qualified/unknown variable reference')
   return env[n.get('name')] if n.get('name') in env else self.resolve(n.get('name'))
  if n.tag=='const':return self.pool.const(t,parse_int(n.get('name')))
  if n.tag=='cond':
   g,a,b=(self.expr(c,env) for c in n)
   return self.pool.ite(g,self.pool.bitcast(a,t),self.pool.bitcast(b,t))
  if n.tag=='sel':
   if len(n)!=3:raise Unsupported('unexpected bit selection')
   x,a,w=(self.expr(c,env) for c in n);lsb=self.pool.value(a);width=self.pool.value(w)
   if lsb is not None and width is not None:return self.pool.project(x,lsb,width,t)
   return self.pool.node('dynamic-slice',t,(),(x,a,w))
  if n.tag not in EXPRS:raise Unsupported('unsupported expression '+n.tag)
  attrs=tuple(sorted((k,v) for k,v in n.attrib.items() if k not in ['loc','dtype_id']))
  return self.pool.node(n.tag,t,attrs,tuple(self.expr(c,env) for c in n))
 def walk(self,nodes,env,guards,events,locals_):
  for n in nodes:
   if n.tag=='var':
    name=n.get('name');locals_.add(name);env[name]=self.pool.node('local-unassigned',self.ty(n),(name,))
    if len(n):
     if len(n)!=1:raise Unsupported('unsupported local initializer')
     env[name]=self.expr(n[0],env)
   elif n.tag=='begin':
    # All local temporaries are inlined; preserve lexical shadowing at exit.
    declared={v.get('name') for v in n if v.tag=='var'};saved={k:env[k] for k in declared if k in env}
    self.walk(list(n),env,guards,events,locals_|declared)
    for k in declared:
     if k in saved:env[k]=saved[k]
     else:env.pop(k,None)
   elif n.tag in ['assign','assigndly']:
    if len(n)!=2:raise Unsupported('bad procedural assignment')
    name=self.base(n[1]);rhs=self.expr(n[0],env)
    if n.tag=='assign' and name in locals_:
     if n[1].tag!='varref':raise Unsupported('partial temporary assignment')
     env[name]=self.pool.bitcast(rhs,self.ty(n[1]))
    else:
     if n.tag=='assign':raise Unsupported('blocking persistent-state update is unsupported')
     if name not in self.states:raise Unsupported('unclassified state '+name)
     lhs=self.lvalue(n[1],env);rhs=self.pool.bitcast(rhs,self.ty(n[1]));self.actions[name].append((events,guards,lhs,rhs))
     if n.tag=='assign':env[name]=rhs
   elif n.tag=='if':
    if len(n) not in [2,3]:raise Unsupported('unexpected conditional shape')
    g=self.expr(n[0],env);yes=dict(env);no=dict(env)
    self.walk([n[1]],yes,guards+((g,True),),events,set(locals_))
    if len(n)==3:self.walk([n[2]],no,guards+((g,False),),events,set(locals_))
    for name in list(env):env[name]=self.pool.ite(g,yes.get(name,env[name]),no.get(name,env[name]))
   else:raise Unsupported('unsupported procedural statement '+n.tag)
 def lvalue(self,n,env):
  if n.tag=='varref':return ()
  if n.tag not in ['sel','arraysel','wordsel']:raise Unsupported('unsupported state destination '+n.tag)
  return self.lvalue(n[0],env)+((n.tag,self.ty(n),tuple(self.expr(x,env) for x in list(n)[1:])),)
 def write(self,old,lhs,value):
  if not lhs:return value
  descriptors=tuple((tag,ty,len(indices)) for tag,ty,indices in lhs)
  indices=tuple(x for _,_,values in lhs for x in values)
  return self.pool.node('update',self.pool.nodes[old][1],descriptors,(old,value,*indices))
 def observable(self):
  roots={('output',n):self.resolve(n) for n,v in self.vars.items() if v.get('dir')=='output'}
  roots.update({('child-input',*key):self.expr(expr,{}) for key,expr in self.cell_inputs.items()})
  return roots

def compare(old,new,pool):
 errors=[];a=old.observable();b=new.observable();common=[]
 for name,var in old.vars.items():
  if not var.get('dir'):continue
  other=new.vars.get(name)
  if other is None or other.get('dir')!=var.get('dir') or old.ty(var)!=new.ty(other):errors.append({'port':name,'error':'old port missing or changed direction/type'})
 for key,x in a.items():
  if key not in b:errors.append({'property':key,'error':'missing old observable'})
  elif x!=b[key]:errors.append({'property':key,'error':'different combinational cone','old':pool.explain(x,2),'new':pool.explain(b[key],2)})
  else:common.append(key)
 states=set();todo=list(a.values());visited=set()
 while todo:
  x=todo.pop()
  if x in visited:continue
  visited.add(x);op,ty,attrs,kids=pool.nodes[x]
  if op in ['undriven','local-unassigned']:errors.append({'error':'undriven functional cone','node':pool.explain(x,0)})
  if op=='state' and attrs[0]==old.label:
   name=attrs[1]
   if name not in states:
    states.add(name)
    if name not in new.states:errors.append({'state':name,'error':'missing matched state'})
    elif old.states[name]!=new.states[name]:errors.append({'state':name,'error':'state type changed'})
    else:
     on=old.next.get(name);nn=new.next.get(name)
     if on!=nn:errors.append({'state':name,'error':'different event/next-state cone','old':pool.explain(on[1],1) if on else None,'new':pool.explain(nn[1],1) if nn else None})
     if old.initial.get(name)!=new.initial.get(name):errors.append({'state':name,'error':'different initial state'})
     if on:todo.extend([on[1],*(v for _,v in on[0])])
  todo.extend(kids)
 return {'passed_local_transition_contract':not errors,'old_observables':len(a),'matched_combinational_properties':len(common),'old_total_state_variables':len(old.states),'functional_state_variables':len(states),'errors':errors}

class Skeleton:
 """Only pure structural drivers; procedural writers remain arbitrary values."""
 def __init__(self,module):
  self.name=module.get('name');self.vars={v.get('name'):v for v in module.findall('var')};self.providers={};self.cells={};self.written=set();self.opaque=False
  def base(n):
   while n.tag in ['sel','arraysel','wordsel']:n=n[0]
   return n.get('name') if n.tag=='varref' else None
  def drive(lhs,value):
   name=base(lhs)
   if name is None:self.opaque=True;return
   if lhs.tag!='varref' or name in self.providers:self.providers[name]=('opaque',)
   else:self.providers[name]=value
  safe={'always','sentree','senitem','begin','var','if','assign','assigndly','varref','const','sel','cond'}|EXPRS
  for n in module:
   if n.tag=='contassign' and len(n)==2:drive(n[1],('xml',n[0]))
   elif n.tag=='instance':
    connections={p.get('name'):p for p in n}
    if len(connections)!=len(n):self.opaque=True
    self.cells[n.get('name')]=(n.get('defName'),connections)
    for p in n:
     if p.tag!='port' or len(p)!=1:self.opaque=True;continue
     if p.get('direction')=='out':drive(p[0],('cell',n.get('name'),p.get('name')))
     elif p.get('direction')!='in':self.opaque=True
   elif n.tag=='always':
    if any(x.tag not in safe for x in n.iter()):self.opaque=True
    for a in n.iter():
     if a.tag in ['assign','assigndly'] and len(a)==2:
      name=base(a[1])
      if name in self.vars:self.written.add(name)
   elif n.tag=='initial':
    items=list(n)
    if len(items)==1 and items[0].tag=='begin':items=list(items[0])
    for a in items:
     if a.tag!='assign' or len(a)!=2 or a[1].tag!='varref' or any(x.tag not in (EXPRS|{'const','cond','sel'}) for x in a[0].iter()):self.opaque=True;continue
     drive(a[1],('xml',a[0]))
   elif n.tag!='var':self.opaque=True

class ConstantCycle(Unsupported):pass
class Constants:
 """Evaluate constant child outputs through exact aliases and formal inputs.

No register is presumed constant from reset or initial value. Unknown values
remain symbolic, and only a literal constant result is used by the contract.
"""
 def __init__(self,skeletons,types):self.modules=skeletons;self.types=types;self.pool=Pool();self.memo={};self.active=set();self.submemo={};self.used={}
 def unknown(self,ty,key):return self.pool.node('opaque',ty,key)
 def signal(self,module,name):
  key=(module,name)
  if key in self.memo:return self.memo[key]
  if key in self.active:raise ConstantCycle('cyclic constant-summary dependency')
  m=self.modules[module];v=m.vars[name];t=self.types.get(v.get('dtype_id'))
  if m.opaque:return self.unknown(t,key)
  self.active.add(key)
  try:
   if v.get('dir')=='input':
    if name in m.providers:raise Unsupported('driven formal input in constant summary')
    value=self.pool.node('formal',t,(module,name))
   elif name in m.written:value=self.unknown(t,key)
   elif name in m.providers:
    p=m.providers[name]
    if p[0]=='xml':value=self.expression(module,p[1])
    elif p[0]=='cell':value=self.cell(module,p[1],p[2])
    else:value=self.unknown(t,key)
   elif len(v)==1 and v[0].tag=='const':value=self.expression(module,v[0])
   else:value=self.unknown(t,key)
   value=self.pool.bitcast(value,t);self.memo[key]=value;return value
  finally:self.active.remove(key)
 def cell(self,parent,cell,port):
  definition,connections=self.modules[parent].cells[cell]
  return self.substitute(self.signal(definition,port),parent,cell,definition)
 def substitute(self,node,parent,cell,definition):
  key=(node,parent,cell)
  if key in self.submemo:return self.submemo[key]
  op,t,attrs,kids=self.pool.nodes[node]
  if op=='formal':
   if attrs[0]!=definition:raise Unsupported('escaped formal in constant summary')
   _,connections=self.modules[parent].cells[cell];p=connections.get(attrs[1])
   value=self.expression(parent,p[0]) if p is not None and len(p)==1 else self.unknown(t,('unconnected',parent,cell,attrs[1]))
   value=self.pool.bitcast(value,t)
  elif op=='opaque':value=self.unknown(t,('instance',parent,cell,*attrs))
  else:value=self.fold(op,t,attrs,tuple(self.substitute(k,parent,cell,definition) for k in kids))
  self.submemo[key]=value;return value
 def expression(self,module,n):
  t=self.types.get(n.get('dtype_id'))
  if n.tag=='varref':
   if set(n.attrib)-{'loc','name','dtype_id'}:raise Unsupported('unsupported qualified constant reference')
   return self.signal(module,n.get('name'))
  if n.tag=='const':return self.pool.const(t,parse_int(n.get('name')))
  if n.tag not in EXPRS|{'cond','sel'}:raise Unsupported('unsupported constant expression '+n.tag)
  attrs=tuple(sorted((k,v) for k,v in n.attrib.items() if k not in ['loc','dtype_id']))
  return self.fold(n.tag,t,attrs,tuple(self.expression(module,x) for x in n))
 def fold(self,op,t,attrs,kids):
  if op=='const':return self.pool.node(op,t,attrs,kids)
  if op=='bitcast':return self.pool.bitcast(kids[0],t)
  if op=='cond':return self.pool.ite(kids[0],self.pool.bitcast(kids[1],t),self.pool.bitcast(kids[2],t))
  if op in ['sel','slice']:
   if op=='slice':a,w=attrs
   else:a,w=self.pool.value(kids[1]),self.pool.value(kids[2])
   if a is not None and w is not None:return self.pool.project(kids[0],a,w,t)
  values=[self.pool.value(k) for k in kids]
  if op=='and' and 0 in values:return self.pool.const(t,0)
  if kids and all(v is not None for v in values):
   a=values[0];b=values[1] if len(values)>1 else None;v=None
   if op=='not':v=~a
   elif op=='and':v=a&b
   elif op=='or':v=a|b
   elif op=='xor':v=a^b
   elif op=='concat':v=(a<<Types.width(self.pool.nodes[kids[1]][1]))|b
   elif op=='extend':v=a
   elif op=='extends':
    width=Types.width(self.pool.nodes[kids[0]][1]);v=a-(1<<width) if a&(1<<(width-1)) else a
   elif op=='add':v=a+b
   elif op=='sub':v=a-b
   elif op=='mul':v=a*b
   elif op=='shiftl':v=a<<b
   elif op=='shiftr':v=a>>b
   elif op=='eq':v=int(a==b)
   elif op=='neq':v=int(a!=b)
   elif op=='lt':v=int(a<b)
   elif op=='lte':v=int(a<=b)
   elif op=='gt':v=int(a>b)
   elif op=='gte':v=int(a>=b)
   elif op=='redor':v=int(bool(a))
   elif op=='redand':v=int(a==(1<<Types.width(self.pool.nodes[kids[0]][1]))-1)
   elif op=='lognot':v=int(not a)
   if v is not None:return self.pool.const(t,v)
  return self.pool.node(op,t,attrs,kids)
 def for_cell(self,parent,cell,port):
  try:
   node=self.cell(parent,cell,port);value=self.pool.value(node)
  except (Unsupported,KeyError,RecursionError):return None
  if value is not None:self.used[(parent,cell,port)]=value
  return value
