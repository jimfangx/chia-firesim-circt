from pathlib import Path
import concurrent.futures,gzip,hashlib,json,os,shutil,stat,sys,tempfile,time
work=Path('.local/config-matrix/fased-multi-control');journal=work/'debug-archive-plain.jsonl'
keep={'post-fame-fased-control-banks.mlir','post-fame-control-address-decode.mlir'}
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
if '--restore' in sys.argv:
 for line in journal.read_text().splitlines():
  r=json.loads(line)
  if 'path' not in r:continue
  p=Path(r['path']);z=Path(r['archive']);assert not p.exists() and digest(z)==r['archive_sha256']
  fd,tmp=tempfile.mkstemp(prefix='.restore-',dir=p.parent);os.close(fd)
  with gzip.open(z,'rb') as src,open(tmp,'wb') as dst:shutil.copyfileobj(src,dst)
  assert digest(Path(tmp))==r['sha256'];os.chmod(tmp,r['mode']);os.utime(tmp,ns=(r['atime_ns'],r['mtime_ns']));os.replace(tmp,p)
 print('restored snapshots');sys.exit(0)

def archive(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and not p.is_symlink();z=p.with_suffix(p.suffix+'.gz');assert not z.exists()
 h=hashlib.sha256();fd,tmp=tempfile.mkstemp(prefix='.archive-',dir=p.parent);os.close(fd)
 try:
  with p.open('rb') as src,gzip.open(tmp,'wb',compresslevel=1) as dst:
   for block in iter(lambda:src.read(1048576),b''):h.update(block);dst.write(block)
  check=hashlib.sha256()
  with gzip.open(tmp,'rb') as src:
   for block in iter(lambda:src.read(1048576),b''):check.update(block)
  assert h.digest()==check.digest();current=p.stat();assert (current.st_ino,current.st_mtime_ns,current.st_size)==(s.st_ino,s.st_mtime_ns,s.st_size)
  record={'path':str(p),'archive':str(z),'sha256':h.hexdigest(),'archive_sha256':digest(Path(tmp)),'bytes':s.st_size,'archive_bytes':Path(tmp).stat().st_size,'mode':stat.S_IMODE(s.st_mode),'atime_ns':s.st_atime_ns,'mtime_ns':s.st_mtime_ns}
  os.replace(tmp,z);return record
 finally:Path(tmp).unlink(missing_ok=True)

with journal.open('x') as log,concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
 log.write(json.dumps({'format':1,'policy':'Only newly generated debug MLIR snapshots in this task progress directory; bank/decoder snapshots are retained. Only terminal probe directories with result.json are eligible; paired plain .json snapshots are disjoint from the other archival journal. The compiler process has exited before any uncompressed file is removed. Exact bytes are verified by decompression before removing the uncompressed copy. Source inputs, annotations and compiler final products are untouched.'})+'\n');log.flush()
 total=0;freed=0
 while True:
  paths=[p for p in (work/'progress').glob('*/candidate/*.mlir') if p.name not in keep and (p.parent.parent/'result.json').exists() and p.with_suffix('.json').exists() and not p.with_name(p.stem+'-all.json').exists() and p.stat().st_size>1048576]
  for r in pool.map(archive,paths):
   # Record and fsync recovery information before removing the redundant copy.
   log.write(json.dumps(r)+'\n');log.flush();os.fsync(log.fileno());p=Path(r['path']);assert digest(p)==r['sha256'];p.unlink();total+=1;freed+=r['bytes']-r['archive_bytes']
  if (work/'native-results.json').exists():
   if not paths:break
  time.sleep(2)
 log.write(json.dumps({'summary':{'archived_snapshots':total,'estimated_freed_bytes':freed}})+'\n');log.flush();print(total,freed,flush=True)
