#!/usr/bin/env python3
"""Losslessly archive non-product diagnostics from completed immutable matrix rows."""
import argparse
import concurrent.futures
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile


if not __debug__:
    raise SystemExit("Archive verification requires Python assertions enabled")

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda:src.read(1048576),b''):h.update(block)
    return h.hexdigest()


def prepare(group):
    path,info=group[0];fd,tmp=tempfile.mkstemp(prefix='.archive-',dir=path.parent);os.close(fd);tmp=Path(tmp)
    try:
        h=hashlib.sha256()
        with path.open('rb') as src,tmp.open('wb') as raw,gzip.GzipFile(filename='',mode='wb',compresslevel=1,fileobj=raw,mtime=0) as dst:
            for block in iter(lambda:src.read(1048576),b''):h.update(block);dst.write(block)
        check=hashlib.sha256()
        with gzip.open(tmp,'rb') as src:
            for block in iter(lambda:src.read(1048576),b''):check.update(block)
        assert h.digest()==check.digest()
        rows=[]
        for path,prior in group:
            current=path.lstat();assert stat.S_ISREG(current.st_mode)
            assert (current.st_dev,current.st_ino,current.st_size,current.st_mtime_ns)==(prior.st_dev,prior.st_ino,prior.st_size,prior.st_mtime_ns)
            archive=path.with_name(path.name+'.gz');assert not archive.exists()
            rows.append({'path':str(path),'archive':str(archive),'sha256':h.hexdigest(),'archive_sha256':digest(tmp),'bytes':prior.st_size,'archive_bytes':tmp.stat().st_size,'mode':stat.S_IMODE(prior.st_mode),'atime_ns':prior.st_atime_ns,'mtime_ns':prior.st_mtime_ns,'group':f'{prior.st_dev}:{prior.st_ino}'})
        return tmp,rows,info.st_blocks*512
    except BaseException:
        tmp.unlink(missing_ok=True);raise


def restore(journal):
    representatives={};count=0
    records=[json.loads(line) for line in journal.read_text().splitlines()]
    for row in records:
        if 'path' in row and Path(row['path']).exists():
            assert digest(Path(row['path']))==row['sha256'];representatives.setdefault(row['group'],Path(row['path']))
    for row in records:
        if 'path' not in row:continue
        p=Path(row['path']);z=Path(row['archive']);assert digest(z)==row['archive_sha256']
        if p.exists():
            assert digest(p)==row['sha256'];os.chmod(p,row['mode']);os.utime(p,ns=(row['atime_ns'],row['mtime_ns']));representatives.setdefault(row['group'],p);continue
        fd,tmp=tempfile.mkstemp(prefix='.restore-',dir=p.parent);os.close(fd);tmp=Path(tmp)
        try:
            if row['group'] in representatives:
                tmp.unlink();os.link(representatives[row['group']],tmp)
            else:
                with gzip.open(z,'rb') as src,tmp.open('wb') as dst:shutil.copyfileobj(src,dst)
                assert digest(tmp)==row['sha256'];os.chmod(tmp,row['mode']);os.utime(tmp,ns=(row['atime_ns'],row['mtime_ns']))
            os.replace(tmp,p);representatives.setdefault(row['group'],p);count+=1
        finally:tmp.unlink(missing_ok=True)
    return count


def archive(roots,journal,minimum):
    assert not journal.exists();groups={};seen=set();receipts=[]
    for root in roots:
        root=root.resolve()
        for receipt in sorted(root.glob('rows/*/result.json')):
            data=json.loads(receipt.read_text())
            if data.get('status')!='compiled':continue
            candidate=receipt.parent/'candidate';assert not candidate.is_symlink();receipts.append(str(receipt))
            for p in sorted(candidate.glob('post-*.json')):
                if p in seen or p.name in data['products']:continue
                seen.add(p);s=p.lstat();assert stat.S_ISREG(s.st_mode) and not p.is_symlink() and p.resolve().is_relative_to(root)
                if s.st_size>=minimum and not p.with_name(p.name+'.gz').exists():groups.setdefault((s.st_dev,s.st_ino),[]).append((p,s))
    # Every hardlink must be included; restoration can then recover its sharing.
    eligible=[g for g in groups.values() if len(g)==g[0][1].st_nlink];files=0;saved=0;group_count=0
    with journal.open('x') as log,concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        log.write(json.dumps({'format':1,'roots':list(map(str,roots)),'policy':'Only non-product post-*.json from completed compiled matrix rows. Original bytes are checked by decompression. Every compressed hardlink group is complete; restore preserves sharing. Source inputs and final products are untouched.'})+'\n');log.flush();os.fsync(log.fileno())
        for offset in range(0,len(eligible),2):
            for tmp,rows,blocks in pool.map(prepare,eligible[offset:offset+2]):
                try:
                    first=Path(rows[0]['archive']);os.replace(tmp,first)
                    for row in rows[1:]:os.link(first,Path(row['archive']))
                    for row in rows:log.write(json.dumps(row)+'\n')
                    log.flush();os.fsync(log.fileno())
                    for row in rows:
                        p=Path(row['path']);assert digest(p)==row['sha256'];p.unlink()
                    files+=len(rows);group_count+=1;saved+=blocks-first.stat().st_blocks*512
                    if group_count%100==0:print(json.dumps({'groups':group_count,'files':files,'estimated_reclaimed_bytes':saved}),flush=True)
                finally:tmp.unlink(missing_ok=True)
        result={'groups':group_count,'files':files,'estimated_reclaimed_bytes':saved};log.write(json.dumps({'summary':result})+'\n');print(json.dumps(result),flush=True)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,action='append',default=[]);p.add_argument('--journal',type=Path,required=True);p.add_argument('--minimum',type=int,default=1048576);p.add_argument('--restore',action='store_true');args=p.parse_args()
    if args.restore:print(json.dumps({'restored':restore(args.journal)}))
    else:archive(args.root,args.journal,args.minimum)
if __name__=='__main__':main()
