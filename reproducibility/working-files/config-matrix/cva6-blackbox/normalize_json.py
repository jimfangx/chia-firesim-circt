"""Normalize pointer-linked JSON into the exploratory analyzer's small tree.

All widths come from the SAME process's type debug dump, joined by actual
pointer identity. Source coordinates and names are never used as identities.
"""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET

def normalize(directory, output):
    directory=Path(directory)
    tree=next(directory.glob('*.tree.json'))
    meta=next(directory.glob('*.meta.json'))
    doc=json.loads(tree.read_text());metadata=json.loads(meta.read_text())
    pointers=metadata['pointers'];nodes={}
    def collect(node):
        if isinstance(node,dict):
            if 'addr' in node:
                assert node['addr'] not in nodes,node['addr']
                nodes[node['addr']]=node
            for value in node.values():
                if isinstance(value,(dict,list)):collect(value)
        elif isinstance(node,list):
            for value in node:collect(value)
    collect(doc)
    dumps=[p for p in sorted(directory.glob('*.tree'),reverse=True) if p.stat().st_size>500]
    assert dumps
    dump=dumps[0];widths={}
    for pointer,width in re.findall(r'@dt=(0x[0-9a-f]+)@\([^)]*?w(\d+)(?:/|\))',dump.read_text()):
        assert pointer not in widths or widths[pointer]==int(width)
        widths[pointer]=int(width)
    def width(node):
        pointer=node.get('dtypep')
        if pointer=='UNLINKED' or pointer is None:return None
        return widths.get(pointers[pointer])
    scopes={key:node for key,node in nodes.items() if node['type']=='SCOPE'}
    scoped={key:node for key,node in nodes.items() if node['type']=='VARSCOPE'}
    primary={}
    for key,node in scoped.items():
        declaration=nodes[node['varp']]
        if declaration.get('isPrimaryIO'):
            assert declaration['name'] not in primary
            primary[declaration['name']]=key
    inverse={key:name for name,key in primary.items()}
    names={key:inverse.get(key,scopes[node['scopep']]['name']+'->'+nodes[node['varp']]['name']+'@'+key) for key,node in scoped.items()}
    root=ET.Element('verilator_xml');netlist=ET.SubElement(root,'netlist');module=ET.SubElement(netlist,'module',name='$root');typetable=ET.SubElement(netlist,'typetable')
    actual_widths=set()
    def attrs(node):
        result={'loc':node.get('loc',''),'json_addr':node['addr']}
        size=width(node)
        if size is not None:result['dtype_id']='w'+str(size);actual_widths.add(size)
        elif 'dtypep' in node:result['dtype_id']='unknown:'+node['dtypep']
        return result
    declarations=set()
    for key,node in scoped.items():
        declaration=nodes[node['varp']];a=attrs(node);a['name']=names[key]
        if declaration.get('isPrimaryIO'):a['dir']=declaration['direction'].lower()
        if declaration.get('isParam'):a['param']='true'
        ET.SubElement(module,'var',a);declarations.add(names[key])
    # Parameters can be referenced without a runtime variable scope.
    for node in nodes.values():
        if node['type']=='VARREF' and node['varScopep']=='UNLINKED':
            declaration=nodes[node['varp']];key='unscoped:'+node['varp']
            if key not in declarations:
                assert declaration.get('isParam'),declaration
                a=attrs(node);a.update(name=key,param='true');ET.SubElement(module,'var',a);declarations.add(key)
    type_names={'ASSIGNW':'contassign','ASSIGNDLY':'assigndly','ASSIGNALIAS':'assignalias','INITIALSTATIC':'initial','SENTREE':'sentree','SENITEM':'senitem'}
    field_orders={
        'ALWAYS':['sensesp','stmtsp'],'INITIAL':['stmtsp'],'INITIALSTATIC':['stmtsp'],
        'IF':['condp','thensp','elsesp'],'CASE':['exprp','itemsp','notParallelp'],
        'CASEITEM':['condsp','stmtsp'],'WHILE':['precondsp','condp','stmtsp','incsp'],
        'SEL':['fromp','lsbp','widthp'],'ARRAYSEL':['fromp','bitp'],
        'COND':['condp','thenp','elsep'],'SENTREE':['sensesp'],'SENITEM':['sensp','condp'],
    }
    for kind in ['ASSIGN','ASSIGNDLY','ASSIGNW','ASSIGNALIAS']:field_orders[kind]=['rhsp','lhsp','timingControlp']
    def convert(node):
        kind=node['type'];a=attrs(node)
        if kind=='VARREF':
            key=node['varScopep'];a['name']=names[key] if key!='UNLINKED' else 'unscoped:'+node['varp']
            assert a['name'] in declarations
        elif kind=='CONST':a['name']=node['name']
        elif kind=='SENITEM':a['edgeType']=node['edgeType']
        tag=type_names.get(kind,kind.lower());result=ET.Element(tag,a)
        if kind in ['VARREF','CONST']:return result
        fields=field_orders.get(kind)
        if fields is None:
            fields=[key for key,value in node.items() if isinstance(value,list)]
            if 'lhsp' in fields and 'rhsp' in fields:fields=['lhsp','rhsp']+[key for key in fields if key not in ['lhsp','rhsp']]
        for field in fields:
            values=node.get(field,[])
            if (kind=='IF' and field in ['thensp','elsesp']) or kind=='WHILE':
                group=ET.SubElement(result,'begin',loop_field=field) if kind=='WHILE' else ET.SubElement(result,'begin')
                for child in values:group.append(convert(child))
            else:
                for child in values:result.append(convert(child))
        return result
    target=ET.SubElement(ET.SubElement(module,'topscope'),'scope')
    for scope in scopes.values():
        for block in scope['blocksp']:target.append(convert(block))
    for size in actual_widths:ET.SubElement(typetable,'basicdtype',id='w'+str(size),left=str(size-1),right='0',name='logic')
    ET.ElementTree(root).write(output,encoding='unicode')
    record=dict(exploratory=True,scoped_variables=len(scoped),primary_ports=len(primary),type_widths=len(actual_widths),pointer_identity_preserved=True,
        sha256={str(p):hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in [tree,meta,dump,Path(output)]})
    Path(str(output)+'.json').write_text(json.dumps(record,indent=2)+'\n')
    return record

if __name__=='__main__':
    import sys
    print(normalize(sys.argv[1],sys.argv[2]))
