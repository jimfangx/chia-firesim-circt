"""Exploratory conservative bit-slice dependency analysis of flattened XML.

Unknown expressions, undriven bits and ambiguous mixed state remain blockers.
This is an investigation tool, not a trusted compiler dependency annotation.
"""
from pathlib import Path
from collections import defaultdict, Counter
from functools import lru_cache
import hashlib
import copy
import json
import re
import sys
import xml.etree.ElementTree as ET

BASE = Path('.local/config-matrix/multi-fased-ddr-mmio/next-boundaries/cva6/elaboration')

def constant(node):
    if node.tag != 'const': return None
    match = re.fullmatch(r"(\d+)'s?([hbd])([0-9a-f]+)", node.attrib.get('name', ''))
    if not match: return None
    value = int(match[3], {'h':16,'b':2,'d':10}[match[2]])
    if "'s" in node.attrib['name'] and value & (1 << (int(match[1])-1)):
        value -= 1 << int(match[1])
    return value

class Analyzer:
    def __init__(self, path):
        self.root = ET.parse(path).getroot()
        self.module = self.root.find('./netlist/module')
        assert len(self.root.findall('./netlist/module')) == 1
        self.scope = self.module.find('topscope/scope')
        self.types = {node.attrib['id']: node for node in self.root.find('./netlist/typetable').iter() if 'id' in node.attrib}
        self.variables = {node.attrib['name']:node for node in self.module.findall('var')}
        self.parents = {name:name for name in self.variables}
        for alias in self.scope.findall('assignalias'):
            a,b = list(alias)
            assert a.tag == b.tag == 'varref'
            assert self.width(a) == self.width(b)
            self.parents[self.canon(a.attrib['name'])] = self.canon(b.attrib['name'])
        self.ports = defaultdict(set)
        for name,node in self.variables.items():
            if node.attrib.get('dir') == 'input': self.ports[self.canon(name)].add(name)
        self.comb = defaultdict(list)
        self.state = defaultdict(list)
        self.initial = defaultdict(list)
        self.unknown_lvalues = Counter()
        self.active = set()
        self.cache = {}
        for node in self.scope:
            if node.tag == 'always':
                tree = node.find('sentree')
                events = list(tree) if tree is not None else []
                clocked = any(x.attrib.get('edgeType') in ['POS','NEG'] for x in events)
                resets = []
                for x in events:
                    if x.attrib.get('edgeType') == 'NEG': resets += list(x)
                self.statements(node, self.state if clocked else self.comb, [], resets)
            elif node.tag in ['contassign','assignalias']:
                if node.tag != 'assignalias': self.statements(node, self.comb, [])
            elif node.tag == 'initial': self.statements(node, self.initial, [])

    def canon(self, name):
        parent = self.parents[name]
        if parent != name: self.parents[name] = self.canon(parent)
        return self.parents[name]

    @lru_cache(None)
    def type_width(self, identifier):
        node = self.types[identifier]; kind = node.tag
        if kind == 'basicdtype': return abs(int(node.attrib.get('left',0))-int(node.attrib.get('right',0)))+1
        if kind in ['refdtype','enumdtype','memberdtype','paramtypedtype']:
            return self.type_width(node.attrib['sub_dtype_id'])
        if kind in ['packarraydtype','unpackarraydtype']:
            bounds = [constant(n) for n in node.find('range')]
            assert None not in bounds
            return (abs(bounds[0]-bounds[1])+1)*self.type_width(node.attrib['sub_dtype_id'])
        if kind == 'structdtype': return sum(self.type_width(x.attrib['sub_dtype_id']) for x in node)
        if kind == 'uniondtype': return max(self.type_width(x.attrib['sub_dtype_id']) for x in node)
        raise ValueError(('unknown dtype', kind, node.attrib))

    def width(self, node): return self.type_width(node.attrib['dtype_id'])

    def lvalue(self, node):
        if node.tag == 'varref': return (self.canon(node.attrib['name']), 0, self.width(node), False)
        if node.tag == 'sel':
            base,offset,width = list(node); result = self.lvalue(base)
            if result is None: return None
            start, length = constant(offset), constant(width)
            if start is not None and length is not None: return (result[0],result[1]+start,length,result[3])
            return (result[0],result[1],result[2],True)
        if node.tag == 'arraysel':
            base,index = list(node); result = self.lvalue(base)
            if result is None: return None
            element = self.width(node); selected = constant(index)
            if selected is not None: return (result[0],result[1]+selected*element,element,result[3])
            return (result[0],result[1],result[2],True)
        return None

    def evaluate(self,node,env):
        value=constant(node)
        if value is not None:return value
        if node.tag=='varref':return env.get(self.canon(node.attrib['name']))
        args=[self.evaluate(c,env) for c in node]
        if None in args:return None
        op=node.tag
        if op=='add':value=sum(args)
        elif op=='sub':value=args[0]-args[1]
        elif op=='mul':value=args[0]*args[1]
        elif op in ['gt','gts']:return int(args[0]>args[1])
        elif op in ['gte','gtes']:return int(args[0]>=args[1])
        elif op in ['lt','lts']:return int(args[0]<args[1])
        elif op in ['lte','ltes']:return int(args[0]<=args[1])
        elif op in ['eq','eqcase']:return int(args[0]==args[1])
        elif op=='sel':value=(args[0]>>args[1])&((1<<args[2])-1)
        elif op=='extend':value=args[0]
        elif op=='not':value=~args[0]
        else:return None
        return value&((1<<self.width(node))-1)

    def substitute(self,node,env):
        result=copy.copy(node);result[:]=[self.substitute(c,env) for c in node]
        value=self.evaluate(result,env) if 'dtype_id' in result.attrib else None
        if value is not None and result.tag!='const':
            width=self.width(result);result=ET.Element('const',dtype_id=result.attrib['dtype_id'],name=f"{width}'h{value&((1<<width)-1):x}",loc=result.attrib.get('loc',''),exploratory_fold='true')
        return result

    def substitute_lvalue(self,node,env):
        result=copy.copy(node)
        if node.tag=='varref':return result
        if node.tag in ['sel','arraysel']:
            children=list(node);result[:]=[self.substitute_lvalue(children[0],env)]+[self.substitute(x,env) for x in children[1:]]
            return result
        result[:]=[self.substitute_lvalue(x,env) for x in node]
        return result

    def statements(self, node, table, controls, resets=(), env=None):
        if env is None:env={}
        if node.tag in ['assign','assigndly','contassign']:
            original_rhs,original_lhs=list(node)
            rhs=self.substitute(original_rhs,env);lhs=self.substitute_lvalue(original_lhs,env);dest=self.lvalue(lhs)
            if dest is None: self.unknown_lvalues[lhs.tag] += 1; return
            # Inlined function bodies own distinct scoped temporaries. Index
            # their assignments before following the expression's return value.
            for expression in rhs.iter('exprstmt'):
                for statement in list(expression)[:-1]:self.statements(statement,table,controls,resets,env.copy())
            indices=[]
            if dest[3]:
                for part in lhs.iter():
                    if part.tag in ['sel','arraysel']:
                        index=list(part)[1]
                        if constant(index) is None:indices.append(index)
            table[dest[0]].append((dest[1],dest[2],rhs,tuple(controls+indices),tuple(resets),dest[3],node.attrib.get('loc')))
            if node.tag=='assigndly':return
            if lhs.tag=='varref':
                value=self.evaluate(rhs,env);key=self.canon(lhs.attrib['name'])
                if value is None:env.pop(key,None)
                else:env[key]=value
            else:env.pop(dest[0],None)
            return
        if node.tag == 'if':
            cond,*branches = list(node)
            cond=self.substitute(cond,env);after=[]
            for branch in branches:
                branch_env=env.copy();self.statements(branch,table,controls+[cond],resets,branch_env);after.append(branch_env)
            for key in list(env):
                if any(branch.get(key)!=env[key] for branch in after):env.pop(key,None)
            return
        if node.tag == 'case':
            cond,*branches = list(node)
            cond=self.substitute(cond,env)
            for branch in branches:self.statements(branch,table,controls+[cond],resets,env.copy())
            env.clear()
            return
        if node.tag in ['while','for']:
            fields={c.attrib.get('loop_field'):c for c in node}
            if set(fields)=={'precondsp','condp','stmtsp','incsp'}:
                steps=list(fields['incsp']);condition=list(fields['condp'])
                if len(steps)==len(condition)==1 and steps[0].tag=='assign' and list(steps[0])[-1].tag=='varref':
                    rhs,lhs=list(steps[0]);index=self.canon(lhs.attrib['name'])
                    # Only statically bounded increasing loops are recognized.
                    # Body writes to the index or runtime bounds remain unknown.
                    writes=set()
                    for statement in fields['stmtsp'].iter():
                        if statement.tag in ['assign','assigndly']:
                            selected=self.lvalue(list(statement)[-1])
                            if selected is not None:writes.add(selected[0])
                    condition_reads={self.canon(v.attrib['name']) for v in condition[0].iter('varref')}
                    increment_reads={self.canon(v.attrib['name']) for v in rhs.iter('varref')}
                    independent_bound=not ((condition_reads|increment_reads)&(writes-{index}))
                    simple_control=not list(fields['precondsp']) and not any(v.tag in ['jumpgo','jumpblock','break','continue','return'] for v in fields['stmtsp'].iter())
                    trial=env.copy();values=[];valid=index not in writes and independent_bound and simple_control and index in trial and trial[index]>=0
                    while valid:
                        enabled=self.evaluate(condition[0],trial)
                        if enabled==0:break
                        if enabled is None or len(values)>=4096:valid=False;break
                        value=trial[index];values.append(value);following=self.evaluate(rhs,trial)
                        if following!=value+1:valid=False;break
                        trial[index]=following
                    if valid:
                        for value in values:
                            env[index]=value
                            self.statements(fields['stmtsp'],table,controls,resets,env)
                        env[index]=trial[index]
                        return
            # Never assume an unknown loop has no effect on an output cone.
            for child in node:self.statements(child,table,controls+[node],resets,env.copy())
            env.clear()
            return
        for child in node:
            if child.tag != 'sentree':self.statements(child,table,controls,resets,env)

    @staticmethod
    def merge(results):
        ports,blockers = set(),set()
        for inputs,unknown in results: ports.update(inputs);blockers.update(unknown)
        return ports,blockers

    def expression(self,node,start=0,size=None):
        if node.tag == 'const': return set(),set()
        if 'dtype_id' not in node.attrib:return set(),{'statement:'+node.tag+':'+node.attrib.get('loc','')}
        size = self.width(node) if size is None else size
        if not size: return set(),set()
        children = list(node)
        if node.tag=='exprstmt':return self.expression(children[-1],start,size)
        if node.tag == 'varref': return self.variable(self.canon(node.attrib['name']),start,size)
        if node.tag == 'concat':
            offset = 0;results=[]
            for child in reversed(children):
                width=self.width(child);lo=max(start,offset);hi=min(start+size,offset+width)
                if hi>lo:results.append(self.expression(child,lo-offset,hi-lo))
                offset+=width
            return self.merge(results)
        if node.tag in ['extend','extends']:
            width=self.width(children[0]);results=[]
            if start<width:results.append(self.expression(children[0],start,min(size,width-start)))
            if node.tag=='extends' and start+size>width:results.append(self.expression(children[0],width-1,1))
            return self.merge(results)
        if node.tag == 'sel':
            base,index,width=children;index_value=constant(index)
            if index_value is not None:return self.expression(base,index_value+start,size)
            return self.merge([self.expression(base),self.expression(index)])
        if node.tag == 'arraysel':
            base,index=children;index_value=constant(index)
            if index_value is not None:return self.expression(base,index_value*self.width(node)+start,size)
            return self.merge([self.expression(base),self.expression(index)])
        if node.tag == 'cond':
            return self.merge([self.expression(children[0]),self.expression(children[1],start,size),self.expression(children[2],start,size)])
        if node.tag in ['and','or','xor','not']:
            return self.merge([self.expression(child,start,min(size,self.width(child)-start)) for child in children if start<self.width(child)])
        if node.tag in ['add','sub','mul','div','moddiv','muls','divs','mods','eq','neq','eqcase','neqcase','eqwild','neqwild','lt','lte','gt','gte','lts','ltes','gts','gtes','redand','redor','redxor','shiftl','shiftr','shiftrs','negate','replicate','countones','clog2','pow','streaml','streamr']:
            return self.merge(self.expression(child) for child in children)
        return set(),{'expression:'+node.tag+':'+node.attrib.get('loc','')}

    def variable(self,name,start,size):
        key=(name,start,size)
        if key in self.cache:return self.cache[key]
        if key in self.active:return set(),{'cycle:'+name}
        if self.ports[name]:return set(self.ports[name]),set()
        self.active.add(key);results=[];covered=[]
        state=self.state[name];comb=self.comb[name]
        for lo,width,rhs,controls,resets,dynamic,loc in state:
            left=max(start,lo);right=min(start+size,lo+width)
            if right<=left:continue
            if any(max(left,c[0])<min(right,c[0]+c[1]) for c in comb):
                results.append((set(),{'mixed-state-and-combinational:'+name}))
            # Classical sequential cut, retaining asynchronous reset paths.
            covered.append((left,right));results += [self.expression(reset) for reset in resets]
        for lo,width,rhs,controls,resets,dynamic,loc in comb:
            left=max(start,lo);right=min(start+size,lo+width)
            if right<=left:continue
            covered.append((left,right))
            if dynamic:results.append(self.expression(rhs))
            else:results.append(self.expression(rhs,left-lo,right-left))
            results += [self.expression(cond) for cond in controls]
        if not covered:
            var=self.variables.get(name)
            initial=self.initial[name]
            initial_constant=bool(initial) and all(self.evaluate(row[2],{}) is not None and all(self.evaluate(c,{}) is not None for c in row[3]) for row in initial)
            if (var is not None and var.attrib.get('param')=='true') or initial_constant:pass
            else:results.append((set(),{'undriven:'+name}))
        else:
            cursor=start
            for lo,hi in sorted(covered):
                if lo>cursor:results.append((set(),{'undriven-bits:'+name+f':{cursor}-{lo}'}))
                cursor=max(cursor,hi)
            if cursor<start+size:results.append((set(),{'undriven-bits:'+name+f':{cursor}-{start+size}'}))
        result=self.merge(results);self.active.remove(key);self.cache[key]=result;return result

def main():
    sys.setrecursionlimit(10000)
    analyzer=Analyzer(BASE/'CVA6CoreBlackbox.xml');results=[]
    for name,node in analyzer.variables.items():
        if node.attrib.get('dir') != 'output':continue
        dependencies,blockers=analyzer.variable(analyzer.canon(name),0,analyzer.width(node))
        results.append(dict(port=name,width=analyzer.width(node),inputs=sorted(dependencies),blockers=sorted(blockers)))
        print(name,sorted(dependencies),'blockers',len(blockers),flush=True)
    out=Path('.local/config-matrix/cva6-blackbox/dependencies.json')
    out.write_text(json.dumps(dict(exploratory=True,all_ports_resolved=all(not r['blockers'] for r in results),outputs=results,unknown_lvalues=dict(analyzer.unknown_lvalues)),indent=2)+'\n')

if __name__=='__main__':main()
