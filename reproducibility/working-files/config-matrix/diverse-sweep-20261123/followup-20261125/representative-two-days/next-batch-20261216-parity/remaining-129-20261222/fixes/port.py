# Local build of 2.12 sources with available Scala 2.13 tools.
def adapt(p,st):
 st=st.replace('subKey: Seq[Any]', 'subKey: scala.collection.Seq[Any]').replace('.parse(args, Unit)', '.parse(args, ())')
 if p.name=='Param.scala':
  st=st.replace('new memory.', 'new vexiiriscv.memory.').replace('new misc.PipelineBuilderPlugin','new vexiiriscv.misc.PipelineBuilderPlugin')
 if p.name=='PmaPlugin.scala':st=st.replace('regions : Seq[PmaRegion]', 'regions : scala.collection.Seq[PmaRegion]')
 if p.name in ('LsuL1Plugin.scala','FetchL1Plugin.scala','PcPlugin.scala'):
  for expr in ['Reg(UInt(32 bits)) init (0)','RegInit(False)','Reg(PC) init (resetVector)']:
   st=st.replace(expr+' simPublic()', '('+expr+').simPublic()')
 changes={
 'Generate.scala':['setPma(plugins, regions)','setPma(plugins)','VexiiRiscv(plugins)'],
 'TilelinkVexiiRiscvFiber.scala':['VexiiRiscv(plugins)'],
 'DecoderPlugin.scala':['host.list[ExecuteLaneService].flatMap(_.getUops().flatMap(_.keysMasked))'],
 'CsrRamPlugin.scala':['CsrListFilter(selDecoder)'],
 'MulPlugin.scala':['sourceToSignal.mapValues(this(_))'],
 'LsuPlugin.scala':['frontend.writeRfFloat))'],
 'PerformanceCounterPlugin.scala':['CsrListFilter(mappings.map(m => m.csrId))'],
 'TrapPlugin.scala':['new AgedArbiter(requests)'],
 'Utils.scala':['lanes = lanes\n','\n    adders\n'],
 'GSharePlugin.scala':['(GSHARE_COUNTER).map(_.msb)'],
 'RegFilePlugin.scala':['readsParameter = readsParameter,','writes.map(_.port)\n']}
 import re
 for text in changes.get(p.name,[]):
  if p.name=='MulPlugin.scala':rep=text+'.toMap'
  elif text.startswith('setPma'):rep=text.replace('plugins','plugins.toSeq').replace('regions','regions.toSeq')
  elif text.startswith(('Vexii','CsrList','val lane','new Aged')):rep=text[:-1]+'.toSeq)'
  elif text.startswith('frontend'):rep=text.replace('Float','Float.toSeq')
  elif text.endswith(','):rep=text[:-1]+'.toSeq,'
  else:rep=text.rstrip()+'.toSeq'+text[len(text.rstrip()):]
  st=st.replace(text,rep)
 if p.name=='TilelinkVexiiRiscvFiber.scala':st=st.replace('plugins.foreach {','plugins.toSeq.foreach {',1)
 if p.name in ['ExecuteLanePlugin.scala','FpuCsrPlugin.scala']:
  st=st.replace('host.list[RegfileService].map(_.elaborationLock) :+', 'host.list[RegfileService].map(_.elaborationLock).toSeq :+').replace('retains(lanes.map(', 'retains(lanes.toSeq.map(')
 if p.name=='Utils.scala':st=st.replace('Lane(from: Seq[LaneSource])','Lane(from: scala.collection.Seq[LaneSource])')
 return st
