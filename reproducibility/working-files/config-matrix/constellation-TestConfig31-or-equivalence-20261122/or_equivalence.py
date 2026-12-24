import re,collections
NODE=re.compile(r'^(\s*)node ([A-Za-z_$][\w$]*) = (.*?)\n?$')
REF=r'[A-Za-z_$][\w$]*'
OR=re.compile(r'or\(('+REF+r'), ('+REF+r')\)$')
def prove(before,after):
 def parse(text):
  nodes={};ors={};lines=text.splitlines(keepends=True)
  for line in lines:
   m=NODE.match(line)
   if not m:continue
   n=m[2];assert n not in nodes,('scoped duplicate SSA node',n);nodes[n]=m[3];o=OR.fullmatch(m[3])
   if o:ors[n]=tuple(o.groups())
  return lines,nodes,ors
 al,an,ao=parse(before);bl,bn,bo=parse(after);assert set(an)==set(bn) and set(ao)==set(bo);assert len(al)==len(bl)
 for n in set(an)-set(ao):assert an[n]==bn[n],('non-OR operation changed',n)
 def canonical(ors):
  cache={};active=set()
  def cone(n):
   if n in cache:return cache[n]
   assert n not in active,('OR cycle',n);active.add(n)
   result=tuple(sorted(cone(ors[n][0])+cone(ors[n][1]))) if n in ors else (n,)
   active.remove(n);cache[n]=result;return result
  return {n:cone(n) for n in ors}
 ac,bc=canonical(ao),canonical(bo);bad={n for n in ao if ac[n]!=bc[n]};changed={n for n in ao if ao[n]!=bo[n]};boundaries={n for n in ao if n not in bad and (n in changed or any(c in bad for c in ao[n]+bo[n]))};assert changed and boundaries
 def bool_width(name,nodes,active=frozenset()):
  assert name not in active and name in nodes,('unknown or cyclic Boolean leaf',name);expr=nodes[name]
  if re.match(r'(?:eq|neq|lt|leq|gt|geq|andr|orr|xorr)\(',expr):return 1
  m=re.fullmatch(r'(?:and|or|xor)\(('+REF+r'), ('+REF+r')\)',expr)
  if m:return max(bool_width(v,nodes,active|{name}) for v in m.groups())
  m=re.fullmatch(r'not\(('+REF+r')\)',expr)
  if m:return bool_width(m[1],nodes,active|{name})
  m=re.fullmatch(r'bits\(.*?, (\d+), (\d+)\)',expr)
  if m:return int(m[1])-int(m[2])+1
  raise AssertionError(('unproved Boolean leaf width',name,expr))
 for n in boundaries:
  assert ac[n]==bc[n]
  for leaf in ac[n]:assert bool_width(leaf,an)==bool_width(leaf,bn)==1
 def normalize(lines,ors,cones):
  result=[];unrewritten=[]
  for line in lines:
   m=NODE.match(line)
   if m and m[2] in bad:continue
   if m and m[2] in boundaries:
    result.append(m[1]+'node '+m[2]+' = PROVED_BITWISE_OR('+','.join(cones[m[2]])+')\n');continue
   result.append(line);unrewritten.append(line)
  text=''.join(unrewritten)
  for n in bad:assert not re.search(r'(?<![A-Za-z0-9_$])'+re.escape(n)+r'(?![A-Za-z0-9_$])',text),('changed internal node observed outside proved OR cone',n)
  return ''.join(result)
 norm_a,norm_b=normalize(al,ao,ac),normalize(bl,bo,bc);assert norm_a==norm_b,'non-OR context changed'
 return {'unobserved_OR_intermediates':sorted(bad),'equivalent_OR_boundary_roots':{n:list(ac[n]) for n in sorted(boundaries)},'normalized_module':norm_a,'node_count':len(an)}
