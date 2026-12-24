from common import *
ah.capabilities()
ah.OUT=HERE
pins=defaultdict(set)
src=sources()
for t,d in src.items():pins[input_pair(read(d/'result.json')['products'])].add(t)
raw,eff,planned,info=ah.historical(set(src)|set(probes),set(),pins)
write(HERE/'scan.json',info)
with open(HERE/'history.jsonl','w') as out:
    for k in sorted(set(raw)|set(eff)|set(planned)):
        print(json.dumps([k,raw.get(k),eff.get(k),planned.get(k)]),file=out)
print(info['files_scanned'],info['key_counts'],info['parse_errors'][:1],info['unparsed_platform_profiles'])
