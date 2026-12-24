from pathlib import Path
import sys,subprocess,json,hashlib,copy,importlib.util
out=Path(__file__).resolve().parent;root=Path('/scratch/jfx/fsim-circt')
spec=importlib.util.spec_from_file_location('cones',out/'cones.py');cones=importlib.util.module_from_spec(spec);spec.loader.exec_module(cones)
OLD='''module Leaf(input [7:0] din,output [7:0] dout);assign dout=din^8'ha5;endmodule
module Probe(input clock,reset,enable,input [7:0] data,output [7:0] out);
reg [7:0] state;wire [7:0] childout;
Leaf child(.din(state),.dout(childout));
always @(posedge clock) begin
 logic [7:0] temporary;
 temporary=data+8'h1;
 if(reset)state<=8'h0;else if(enable)state<=temporary;
end
assign out=childout^8'h3c;
endmodule
'''
NEW=OLD.replace('input clock,reset,enable,','input debug_select,input clock,reset,enable,').replace('output [7:0] out);','output [15:0] debug_out,output [7:0] out);').replace('reg [7:0] state;','reg [15:0] debug_counter;\nreg [7:0] state;').replace('assign out=childout',"always @(posedge clock)if(reset)debug_counter<=0;else debug_counter<=debug_counter+16'h1;\nassign debug_out=debug_counter;\nassign out=childout")
def xml(label,source):
 p=out/'controls-v4'/label;p.mkdir(parents=True,exist_ok=False);sv=p/'test.sv';sv.write_text(source);result=p/'test.xml'
 cmd=[str(root/'.conda-env/bin/verilator'),'--xml-only','--xml-output',str(result),'--top-module','Probe','-DSYNTHESIS','-Wno-fatal',str(sv)]
 with (p/'tool.log').open('w') as log:r=subprocess.run(cmd,cwd=p,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(label,(p/'tool.log').read_text());skeletons={};parsed=cones.load_xml(result,skeletons=skeletons);return (*parsed,skeletons)
def compare(a,b):
 am,ap,at,_,ask=a;bm,bp,bt,_,bsk=b;pool=cones.Pool();report=[];ak=cones.Constants(ask,at);bk=cones.Constants(bsk,bt)
 for name in am:
  if name not in bm:return False,{'missing':name}
  ca=cones.Contract(am[name],ap,at,pool,name,ak);cb=cones.Contract(bm[name],bp,bt,pool,name,bk);d=cones.compare(ca,cb,pool);report.append((name,d))
 return all(d['passed_local_transition_contract'] for _,d in report),report
old=xml('original',OLD);new=xml('retained-extra-debug',NEW);ok,detail=compare(old,new);assert ok,detail
# Signed aliases retain their assignment bit patterns; conditional result
# typing must not turn these aliases into a false difference.
signed=NEW.replace("assign out=childout^8'h3c;","wire signed [7:0] signed_alias=childout; wire [7:0] typed_alias=debug_select?signed_alias:childout; assign out=typed_alias^8'h3c;")
ok,reason=compare(old,xml('signed-alias',signed));assert ok,reason
# A newly retained constant-valued port is compared through the complete child
# body and actual input binding, never presumed constant from its name/reset.
const_old=OLD.replace("assign out=childout^8'h3c;","assign out=8'h5a;").replace('wire [7:0] childout;','wire [7:0] childout; wire [7:0] retained_wire;').replace('Leaf child(',"Forward retained(.in(8'h5a),.out(retained_wire)); Leaf child(")+"module Forward(input [7:0] in,output [7:0] out);assign out=in;endmodule\n"
const_new=const_old.replace("assign out=8'h5a;","assign out=retained_wire;")
cold=xml('constant-reference',const_old);cnew=xml('constant-retained-port',const_new);ok,reason=compare(cold,cnew);assert ok,reason
for label,text in [('constant-input-changed',const_new.replace(".in(8'h5a)",".in(8'h5b)")),('state-is-not-a-constant',const_new.replace('assign out=in;','reg [7:0] s=0;always @(posedge in[0])s<=in;assign out=s;'))]:
 try:ok,reason=compare(cold,xml(label,text))
 except cones.Unsupported as e:ok=False;reason=str(e)
 assert not ok,(label,'incorrectly accepted constant claim')
cases=[]
def run(label,text):
 variant=xml(label,text)
 try:ok,reason=compare(old,variant)
 except cones.Unsupported as e:ok=False;reason=str(e)
 assert not ok,(label,'accepted altered RTL');cases.append({'case':label,'rejected':True,'detail':reason})
for label,before,after in [
 ('state-data',"temporary=data+8'h1;","temporary=data+8'h2;"),
 ('clock-edge','always @(posedge clock) begin','always @(negedge clock) begin'),
 ('clock-source','always @(posedge clock) begin','always @(posedge enable) begin'),
 ('reset-polarity','if(reset)state<=','if(!reset)state<='),
 ('reset-value',"if(reset)state<=8'h0;","if(reset)state<=8'h1;"),
 ('enable','else if(enable)state<=','else if(!enable)state<='),
 ('child-input','.din(state)','.din(data)'),
 ('output',"assign out=childout^8'h3c;","assign out=childout^8'h3d;"),
 ('child-body',"dout=din^8'ha5","dout=din^8'ha4"),
 ('new-debug-input-affects-old',"assign out=childout^8'h3c;","assign out=childout^{7'h0,debug_select};"),
 ('new-debug-state-affects-old',"assign out=childout^8'h3c;","assign out=childout^debug_counter[7:0];"),
 ('initial-state','reg [7:0] state;','reg [7:0] state=1;'),
 ('port-width','output [7:0] out);','output [6:0] out);'),
 ('update-priority','else if(enable)state<=temporary;',"else if(enable)state<=temporary; if(enable)state<=8'h7;"),
]:
 assert before in NEW,label;run(label,NEW.replace(before,after,1))
# Malformed/unsupported XML controls ensure the analyzer does not treat them as
# equivalent by omitting statements, drivers, events or lexical dependencies.
for label,alter in [
 ('unknown-statement',lambda m: m.append(__import__('xml.etree.ElementTree',fromlist=['Element']).Element('unknown-semantic-operation'))),
 ('duplicate-driver',lambda m:m.append(copy.deepcopy(m.find('contassign')))),
 ('missing-next-state',lambda m:m.remove(m.find('always'))),
 ('hierarchical-reference',lambda m:m.find('.//contassign/varref').set('hier','elsewhere')),
]:
 mutant=copy.deepcopy(new);alter(mutant[0]['Probe'])
 try:ok,reason=compare(old,mutant)
 except cones.Unsupported as e:ok=False;reason=str(e)
 assert not ok,(label,'accepted altered XML');cases.append({'case':label,'rejected':True,'detail':reason})
record={'status':'passed_actual_Verilator_XML_transition_contract_controls','positive_extra_debug_ports_and_state':True,'negative_cases':len(cases)+2,'cases':cases,'constant_binding_negatives':2,'positive_signed_alias':True,'positive_complete_child_constant_binding':True,'analyzer_sha256':hashlib.sha256((out/'cones.py').read_bytes()).hexdigest(),'test_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'scope':'Reference-analyzer controls only, not actual87-module equivalence or target matrix passes. Typed common outputs, old child inputs, sequential events/next-state/initial conditions and transitive functional state; extra debug state remains in actual test RTL.','full_matrix_complete':False}
(out/'controls-verification-v4.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(cases),flush=True)
