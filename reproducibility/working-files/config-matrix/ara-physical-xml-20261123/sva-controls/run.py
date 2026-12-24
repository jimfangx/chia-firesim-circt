from pathlib import Path
import subprocess,json,hashlib,xml.etree.ElementTree as E
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;tool=root/'.conda-env/bin/verilator';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();source=out/'Probe.sv';config=out/'SVA.vlt';body='''module Probe(input logic clk, input logic rst, input logic a, output logic y);
default clocking cb @(posedge clk); endclocking
default disable iff (rst);
assign y=a;
endmodule
''';source.write_text(body);config.write_text('`verilator_config\nlint_off -rule UNSUPPORTED -file '+json.dumps(str(source))+' -lines 3\n');cases=[]
def run(name,configured):
 cmd=[str(tool),'--xml-only','--no-assert','--top-module','Probe','--Mdir',str(out/name),'--xml-output',str(out/(name+'.xml')),*([str(config)] if configured else []),str(source)];r=subprocess.run(cmd,cwd=root,capture_output=True,text=True);(out/(name+'.log')).write_text(r.stdout+r.stderr);(out/(name+'.sv')).write_text(source.read_text());cases.append(dict(name=name,command=cmd,returncode=r.returncode,source_sha256=D(source),log_sha256=D(out/(name+'.log'))));return r
r=run('original-SVA-unsupported',False);assert r.returncode!=0 and 'Unsupported: default disable iff' in r.stderr,r.stderr
r=run('SVA-only-rule',True);assert r.returncode==0,r.stderr
source.write_text(body.replace('default disable iff (rst);',''));r=run('no-SVA-reference',False);assert r.returncode==0,r.stderr
# Compare actual elaborated functional AST; only source coordinates differ.
def functional(path):
 tree=E.parse(path).getroot();module=tree.find('netlist/module');assert module is not None
 def normalize(e):return (e.tag,tuple(sorted((k,v) for k,v in e.attrib.items() if k!='loc')),tuple(normalize(c) for c in e))
 return normalize(module)
assert functional(out/'SVA-only-rule.xml')==functional(out/'no-SVA-reference.xml')
source.write_text(body.replace('assign y=a;','assign y=a;\nwire q;\nrpmos unsupported_primitive(q,a,clk);'));r=run('unsupported-data-primitive-still-rejects',True);assert r.returncode!=0 and 'rpmos' in r.stderr,r.stderr
record=dict(status='passed_precise_SVA_only_unsupported_rule_and_unchanged_functional_AST_controls',producer_sha256=D(Path(__file__)),configuration_sha256=D(config),cases=cases,scope='Installed Verilator with assertions disabled, exact default-disable source line allowed. Functional AST matches no-SVA reference exactly except locations; an unsupported data primitive outside the single allowed line still rejects. Original complete Ara source remains untouched; no hardware blackboxing or complete Ara pass inferred.',full_matrix_complete=False);(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'])
