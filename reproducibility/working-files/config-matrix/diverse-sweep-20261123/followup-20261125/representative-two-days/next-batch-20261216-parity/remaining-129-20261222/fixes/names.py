from retry import *
build=D/'vex-build'
def rebuild(name,file,edits):
 args=read(build/(name+'.json'))
 args=args[:args.index(next(a for a in args if a.endswith('.scala')))]
 file=ROOT/'generators/vexiiriscv/VexiiRiscv'/file
 patch=build/file.name
 txt=file.read_text()
 for before,after in edits:
  assert txt.count(before)>=1
  txt=txt.replace(before,after)
 patch.write_text(txt)
 subprocess.run(args+[str(patch)],cwd=build,check=True)
rebuild('core','ext/SpinalHDL/core/src/main/scala/spinal/core/Bundle.scala',[('case seq: Seq[_]', 'case seq: scala.collection.Seq[_]')])
rebuild('vex','src/main/scala/vexiiriscv/schedule/DispatchPlugin.scala',[('for (rs <- readAccess)', 'for (rs <- readAccess.toList)')])
