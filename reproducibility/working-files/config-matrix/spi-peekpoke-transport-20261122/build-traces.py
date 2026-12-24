from pathlib import Path
import hashlib,json,shlex,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;old=root/'.local/config-matrix/spi-flash-host-source-20261122'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();record=json.loads((old/'verification.json').read_text());assert record['status']=='passed' and record['all_invocations_finished']
text=(old/'test.cpp').read_text();text=text.replace('struct command {','static std::ofstream pinTrace;\nstruct command {',1);text=text.replace('auto now=model.exchange(pins);++exchanges;', 'auto now=model.exchange(pins);++exchanges;\n  if(pinTrace)pinTrace<<unsigned(pins.sck|(pins.cs<<1)|(pins.reset<<2)|(pins.data<<3)|(pins.drive<<7))<<" "<<unsigned(now.resolved)<<"\\n";')
text=text.replace('if(a=="+drop-falling")', 'if(a.find("+trace=")==0){pinTrace.open(a.substr(7));require(bool(pinTrace),"trace output failed");}\n   if(a=="+drop-falling")')
source=out/'trace-source.cpp';source.write_text(text);cases=[]
for previous in record['cases']:
 name=previous['name'];obj=old/('obj-'+name);exe=out/('trace-'+name);image=out/(name+'-trace-image.bin');shutil.copy2(previous['initial_image_path'],image)
 # Reuse the ORIGINAL already-verified Verilated source model objects. Only
 # this independent test driver's addition of pin logging is compiled anew.
 objects=[obj/n for n in ['VFlashHostTop__ALL.a','plusarg_file_mem.o','verilated.o','verilated_dpi.o','verilated_threads.o']]
 cxx=root/'.conda-env/bin/x86_64-conda-linux-gnu-c++';include=root/'.conda-env/share/verilator/include'
 cmd=[str(cxx),'-std=c++17','-O2','-I'+str(obj),'-I'+str(old),'-I'+str(include),'-I'+str(include/'vltstd'),f'-DSOURCE_FLASH_CAPACITY={previous["capacity_bytes"]}',f'-DSOURCE_FLASH_READONLY={int(previous["readonly"])}',str(source)]+list(map(str,objects))+['-pthread','-latomic','-o',str(exe)]
 pins={str(p):D(p) for p in [source,old/'source_flash.h',old/'verification.json']+objects}
 with (out/(name+'-trace-build.log')).open('w') as log:p=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(out/(name+'-trace-build.log')).read_text()[-3000:]
 trace=out/(name+'-pins.txt');run=[str(exe),'+spiflash0='+str(image),'+trace='+str(trace)]
 with (out/(name+'-trace-run.log')).open('w') as log:r=subprocess.run(run,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(out/(name+'-trace-run.log')).read_text()[-3000:]
 rows=[tuple(map(int,l.split())) for l in trace.read_text().splitlines()];assert len(rows)==6601 and all(0<=p<2048 and 0<=q<16 for p,q in rows)
 assert all(D(p)==h for p,h in pins.items())
 cases.append({'name':name,'compile_command':cmd,'run_command':run,'pin_frames':len(rows),'trace':str(trace),'trace_sha256':D(trace),'final_image':str(image),'final_image_sha256':D(image),'input_sha256':pins})
 print('Original source checked SPI pin waveform',name,len(rows),flush=True)
(out/'traces.json').write_text(json.dumps({'status':'passed','cases':cases,'scope':'6601pin exchanges per original parameter set from original source-backed model under the independently checked14command image protocol. Test-only trace logging; these waveforms drive a registered-pin transport fixture, not a substitute Chipyard controller.','full_matrix_complete':False},indent=2)+'\n')
