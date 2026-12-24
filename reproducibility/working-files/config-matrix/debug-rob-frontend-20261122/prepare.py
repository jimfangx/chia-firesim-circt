from pathlib import Path
import hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
original=root/'generators/rocket-chip/src/main/scala/rocket/DebugROB.scala';s=original.read_text()
# Only the DebugROB factory object dispatches to host shims. Original three
# BlackBox definitions, source resources, and HardDebugROB implementation remain.
a=s.index('object DebugROB {');b=s.index('\nclass TaggedInstruction',a);obj=s[a:b]
for name,call in [('pushTrace','configmatrix.SourceDebugROBHardware.pushTrace(clock, reset, hartid, trace, should_wb, has_wb, wb_tag)'),('popTrace','configmatrix.SourceDebugROBHardware.popTrace(clock, reset, hartid)'),('pushWb','configmatrix.SourceDebugROBHardware.pushWb(clock, reset, hartid, valid, tag, data)')]:
 m=re.search(r'  def '+name+r'\([\s\S]*?\)\(implicit p: Parameters\)(?:: [^{]+)? = \{',obj);assert m,name
 start=m.end();depth=1;i=start
 while depth:
  if obj[i]=='{':depth+=1
  elif obj[i]=='}':depth-=1
  i+=1
 body=obj[start:i-1]
 obj=obj[:start]+'\n    if (p(configmatrix.SourceDebugROBEnabled)) {\n      '+call+'\n    } else {'+body+'\n    }\n  '+obj[i-1:]
s=s[:a]+obj+s[b:];(out/'source/DebugROB.scala').write_text(s)
original_fire=root/'generators/firechip/chip/src/main/scala/FireSim.scala';f=original_fire.read_text()
f=f.replace('  var featureReset: Option[Bool] = None','  var featureReset: Option[Bool] = None\n  var sourceModelReferenceClock: Option[Clock] = None')
needle='    val clockBridge = Module(new RationalClockBridge(ratClocks.map(_._1)))';assert f.count(needle)==1
f=f.replace(needle,'    sourceModelReferenceClock = Some(instantiatedClocks(pllConfig.referenceFreqMHz.toInt)._1)\n'+needle)
needle='  lazy val peekPokeBridge = PeekPokeBridge(harnessBinderClock, dummy, peekPokeSignals.toSeq: _*)';assert f.count(needle)==1
f=f.replace(needle,'''  lazy val peekPokeBridge = {
    val stepClock = if (p(configmatrix.SourceDebugROBEnabled))
      harnessClockInstantiator.asInstanceOf[FireSimClockBridgeInstantiator].sourceModelReferenceClock.get
    else harnessBinderClock
    PeekPokeBridge(stepClock, dummy, peekPokeSignals.toSeq: _*)
  }''')
(out/'source/FireSim.scala').write_text(f)
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
(out/'source-transform.json').write_text(json.dumps({'status':'prepared','input_sha256':{str(p):D(p) for p in [original,original_fire,Path(__file__)]},'outputs':{str(p):D(p) for p in (out/'source').glob('*.scala')},'scope':'Isolated conditional factory dispatch, original DebugROB classes retained, source-only host shims and fastest-reference PeekPoke clock. Existing source files and all active JARs unchanged.'},indent=2)+'\n')
