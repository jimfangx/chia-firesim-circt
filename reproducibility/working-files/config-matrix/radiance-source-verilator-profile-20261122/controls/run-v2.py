from pathlib import Path
import subprocess,json,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;verilator=root/'.conda-env/bin/verilator';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();source=out/'probe.sv';config=out/'source-rule.vlt';body='''module ProfileProbe(input logic clk, input logic[7:0] d, output logic[7:0] o);
parameter N=2;
logic [0:N][7:0] q;
assign q[0]=d;
always_ff @(posedge clk) begin
for (int i=0;i<N;i++) q[i+1]<=q[i];
end
assign o=q[N];
endmodule
''';source.write_text(body);config.write_text('`verilator_config\nlint_off -rule BLKANDNBLK -file '+json.dumps(str(source))+' -lines 1-9\n');cases=[]
def run(name,rule):
 cmd=[str(verilator),'--lint-only','--top-module','ProfileProbe','-Wno-fatal',*([str(config)] if rule else []),str(source)];r=subprocess.run(cmd,cwd=root,capture_output=True,text=True);(out/(name+'.log')).write_text(r.stdout+r.stderr);case=dict(name=name,command=cmd,returncode=r.returncode,source_sha256=D(source),log_sha256=D(out/(name+'.log')));cases.append(case);return r
r=run('unconfigured-original-pipeline',False);assert r.returncode!=0 and 'BLKANDNBLK' in r.stderr,r.stderr
r=run('only-original-source-region-configured',True);assert r.returncode==0,r.stderr
source.write_text('\n'*20+body);r=run('same-diagnostic-outside-region-still-rejects',True);assert r.returncode!=0 and 'BLKANDNBLK' in r.stderr,r.stderr
source.write_text(body.replace('assign o=q[N];','assign o=q[N];\nKnown child(.missing(d));')+'module Known(input logic[7:0] actual); endmodule\n');r=run('structural-pin-fault-inside-region-still-rejects',True);assert r.returncode!=0 and 'PINNOTFOUND' in r.stderr,r.stderr
record=dict(status='passed_source_profile_region_boundary_and_structural_negative_controls',producer_sha256=D(Path(__file__)),configuration_sha256=D(config),cases=cases,scope='Installed Verilator reproduces original packed pipeline assignment diagnostic, admits only configured source region, rejects identical diagnostic outside it, and still rejects a bad pin inside the allowed region. No source or diagnostic category blanket suppression.',full_matrix_complete=False);(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'])
