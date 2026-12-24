from common import *
ah.capabilities()
ah.OUT=HERE
pins=defaultdict(set)
for t,d in origins().items():
    k=input_pair(read(d/'result.json')['products'])
    if k:pins[k].add(t)
for r in csv.DictReader(open(OUT/'targeted/requested-gaps.csv')):
    if r['target'] in targets:
        k=input_pair(read(LOCAL/r['source']).get('inputs'))
        if k:pins[k].add(r['target'])
for path in (LOCAL/BASELINES/"inputs").glob("*/result.json"):
    x=read(path)
    if x["target"] in aliases.values() and input_pair(x["products"]):pins[input_pair(x["products"])].add(x["target"])
raw,eff,planned,info=ah.historical(targets|set(aliases.values()),set(),pins)
write(HERE/'scan.json',info)
with open(HERE/'history.jsonl','w') as f:
    for k in sorted(set(raw)|set(eff)|set(planned)):
        print(json.dumps([k,raw.get(k),eff.get(k),planned.get(k)]),file=f)
print(info['files_scanned'],info['key_counts'],info['parse_errors'][:3],info['unparsed_platform_profiles'])
