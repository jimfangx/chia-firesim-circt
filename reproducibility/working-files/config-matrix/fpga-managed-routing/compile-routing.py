from pathlib import Path
import json,subprocess
w=Path('/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-routing')
cmd=['/usr/bin/c++', '-I/scratch/jfx/fsim-circt/sims/firesim/sim/goldengate-circt/include', '-I/scratch/jfx/fsim-circt/.conda-env/riscv-tools/include', '-isystem', '/scratch/jfx/fsim-circt/.conda-env/include', '-O3', '-DNDEBUG', '-fno-rtti', '-MD', '-MT', '/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-routing/routing.o', '-MF', '/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-routing/routing.o.d', '-o', '/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-routing/routing.o', '-c', '/scratch/jfx/fsim-circt/sims/firesim/sim/goldengate-circt/lib/Transforms/FPGAManagedControlRouting.cpp']
with (w/"routing-compile.log").open("w") as log:p=subprocess.run(cmd,cwd='/scratch/jfx/fsim-circt/.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
print("routing compile",p.returncode,flush=True)
assert p.returncode==0
(w/"routing-compile.json").write_text(json.dumps(dict(command=cmd,returncode=p.returncode),indent=2)+"\n")
