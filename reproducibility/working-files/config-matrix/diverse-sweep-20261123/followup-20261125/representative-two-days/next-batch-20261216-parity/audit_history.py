#!/usr/bin/env python3
"""Compare planned compiler recipes with previous FireSim matrix evidence."""
from collections import Counter, defaultdict
from fnmatch import fnmatch
from pathlib import Path
import csv
import json
import os

from generate import NIC_TARGETS, AXES, BOARDS, DEFAULTS, LEVELS, LOCAL, OUT, read, lines
import matrix

ILA_CLASSES = {'midas.targetutils.FirrtlFpgaDebugAnnotation', 'midas.InternalFirrtlFpgaDebugAnnotation'}
BASES = {value: key for key, value in BOARDS.items()} | {'DefaultF2Config': 'f2', 'DefaultF1Config': 'f1',
                                                          'DefaultVitisConfig': 'vitis'}
PROFILE_ALIASES = {
    'DefaultF2FRFCFS16GBQuadRankConfig': ('FRFCFS16GBQuadRank','DefaultF2Config'),
    'DefaultF2FRFCFS64GBQuadRankConfig': ('FRFCFS64GBQuadRank','DefaultF2Config'),
    'DefaultF2LLCConfig': ('FRFCFS64GBQuadRankLLC4MB','DefaultF2Config'),
    'MCRams': ('WithMultiCycleRamModels',),
    'MTModels': ('WithModelMultiThreading',),
}
FRAGMENTS = {v:a for a in AXES for v in LEVELS[a] if v and a != 'ila'}
SOURCE_PATTERNS = (
    'result.json', '*-result.json', 'native-result*.json', '*receipt*.json', '*replay*.json',
    '*verification*.json', '*-audit*.json', '*-handoff.json', '*-resolutions.json', '*progress*.json',
    '*terminal*.json', '*coverage*.json', '*reconciliation*.json', '*ledger*.json', 'summary.json',
    '*.jsonl', 'tested-cases.csv',
)
NOT_COMPILED = {'elaborated','elaboration_failed','adaptation_failed','platform_unresolved',
                'excluded','skipped','skipped_dependency','prepared','planned','started','interrupted',
                'ineligible', 'source_platform_unsupported'}
RESULT_STATUS = {'compiled','audited','compile_failed','failed','passed','compiled_pending_product_audit',
                 'failed_output_audit','replayed','activation_missing','needs_counter_event_selection'}


def flag(argv, name):
    for i, value in enumerate(argv):
        if value == name and i+1 < len(argv):
            return argv[i+1]
        if value.startswith(name+'='):
            return value.split('=',1)[1]
    return None


def profile_case(text, argv):
    if not isinstance(text, str):
        return None
    settings = DEFAULTS.copy()
    options = [f for part in text.split('_') for f in PROFILE_ALIASES.get(part,(part,))]
    board = None
    ila = False
    depth = flag(argv,'--ila-depth')
    for value in options:
        if value in BASES:
            board = BASES[value]
        elif value in FRAGMENTS:
            settings[FRAGMENTS[value]] = value
        elif value == 'WithAutoILA':
            ila = True
        elif value.startswith('ILADepth'):
            depth = depth or value.removeprefix('ILADepth')
        elif value != 'BaseBridgesConfig':
            return None
    if ila:
        depth = depth or '1024'
        settings['ila'] = 'WithAutoILA_ILADepth'+depth
    settings['nic_mode'] = flag(argv,'--nic-mode') or 'normal'
    return board, settings


from functools import cache

@cache
def capabilities():
    return read(OUT/'capabilities.json')


def key(target, board, settings, no_ila_probes, effective):
    s = DEFAULTS | settings
    if effective:
        if s['ram'] == 'MCRams':
            s['ram'] = 'WithMultiCycleRamModels'
        if s['threading'] == 'MTModels':
            s['threading'] = 'WithModelMultiThreading'
        if s['counter'] == 'WithAutoCounterPrintf':
            s['prints'] = 'WithPrintfSynthesis'
        if s['ila'] and target in no_ila_probes:
            s['ila'] = 'WithAutoILA'
    if effective:
        caps = capabilities().get(target, {})
        for name in AXES:
            if not caps.get(name,True):
                s[name] = ''
    return target, board, tuple(s[name] for name in AXES), s['nic_mode'] if target in NIC_TARGETS else None


def input_pair(pins):
    if isinstance(pins,dict):
        fir, anno = pins.get('FireSim.fir'),pins.get('FireSim.anno.json')
        if isinstance(fir,str) and isinstance(anno,str):
            return fir, anno
    return None


def historical(targets, no_ila_probes, known_inputs=None):
    known_inputs = known_inputs or {}
    raw, effective, planned = {}, {}, {}
    hits = Counter()
    sources = Counter()
    input_aliases = set()
    unparsed = Counter()
    inputs = {}

    def get_target(argv):
        for token in argv:
            if token.endswith('.fir'):
                receipt = Path(token).parent/'result.json'
                if receipt not in inputs:
                    inputs[receipt] = read(receipt).get('target') if receipt.is_file() else None
                if inputs[receipt]:
                    return inputs[receipt]
        return None

    def visit(node, path, loc, inherited=None):
        if not isinstance(node, dict):
            if isinstance(node,list):
                for i,value in enumerate(node):
                    visit(value,path,f'{loc}[{i}]',inherited)
            return
        case = node.get('case')
        if not isinstance(case,dict):
            case = node
        current_target = case.get('target')
        target = current_target if isinstance(current_target,str) else inherited
        argv = node.get('command') or node.get('argv') or []
        if not isinstance(argv,list) or not all(isinstance(v,str) for v in argv):
            argv = []
        compiler = node.get('compiler')
        if not argv and isinstance(compiler,dict):
            argv = compiler.get('command',[])
            if not isinstance(argv,list) or not all(isinstance(v,str) for v in argv):
                argv = []
        actual_profile = flag(argv,'--platform-config')
        if target not in targets and actual_profile and not target:
            target = get_target(argv)
        # Successful rows, failures and archived evidence may have only a
        # case object. Plan manifests stay separate from executed evidence.
        status = node.get('status')
        if not isinstance(status,str):
            status = None
        event = node.get('event')
        if not isinstance(event,str):
            event = None
        execution = ('returncode' in node or (isinstance(compiler,dict) and 'returncode' in compiler)
                     or event in ('terminal','replay_terminal')
                     or status in RESULT_STATUS or bool(node.get('prior_pass'))
                     or bool(node.get('prior_receipt')) or bool(node.get('native_receipt'))
                     or bool(node.get('receipt_sha256') and node.get('products')))
        board, settings = case.get('platform'), case.get('settings')
        if isinstance(settings,str):
            try:
                settings = json.loads(settings)
            except ValueError:
                settings = None
        pins = node.get('inputs')
        meta = node.get('prerequisite_evidence')
        if not pins and isinstance(meta,dict):
            pins = meta.get('input_sha256')
        same_input_targets = known_inputs.get(input_pair(pins), ())
        matched_targets = set(same_input_targets)
        if target in targets:
            matched_targets.add(target)
        if matched_targets:
            fallback = node.get('effective_profile') or node.get('profile')
            parsed = profile_case(actual_profile or fallback, argv)
            evidence = [str(path.relative_to(LOCAL)),loc,status or event]
            recipes = []
            if isinstance(board,str) and board in BOARDS and isinstance(settings,dict) and all(
                    isinstance(settings.get(a,''),str) for a in AXES):
                recipes.append((board, settings))
            if parsed and parsed[0] in BOARDS and parsed not in recipes:
                recipes.append(parsed)
            elif actual_profile and not parsed and execution:
                unparsed[str(actual_profile)] += 1
            for p,s in recipes:
                for matched in sorted(matched_targets):
                    original = key(matched,p,s,no_ila_probes,False)
                    normalized = key(matched,p,s,no_ila_probes,True)
                    if execution and status not in NOT_COMPILED and event != 'started':
                        raw.setdefault(original,evidence)
                        effective.setdefault(normalized,evidence)
                        hits[matched] += 1
                        sources[path.suffix] += 1
                        if target and matched != target:
                            input_aliases.add((target,matched))
                    elif path.suffix == '.jsonl' and (path.name in {'cases.jsonl','backfill.jsonl','initial-cases.jsonl'}
                                                     or 'replacement' in path.name):
                        planned.setdefault(normalized,evidence)
        for name, value in node.items():
            if name in {'case','settings','compiler','products','outputs','input_sha256','input_sha256s',
                        'history_sources','generated_paths','members','input_details','prerequisite_evidence'}:
                continue
            if isinstance(value,(list,dict)):
                visit(value,path,f'{loc}.{name}',target if target in targets else None)

    scanned = Counter()
    errors = []
    empty_files = []
    for folder, dirs, files in os.walk(LOCAL):
        parent = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in {
            '.git','__pycache__','candidate','classes','target','inputs','blackboxes','sdk',
        } and parent/d != OUT)
        for name in sorted(files):
            if not any(fnmatch(name,pat) for pat in SOURCE_PATTERNS):
                continue
            path=parent/name
            try:
                if path.stat().st_size == 0:
                    empty_files.append(str(path.relative_to(LOCAL)))
                    continue
                if path.suffix=='.jsonl':
                    for i,e in enumerate(lines(path),1):
                        visit(e,path,str(i))
                elif path.suffix=='.csv':
                    with path.open(newline='') as stream:
                        for i,e in enumerate(csv.DictReader(stream),2):
                            visit(e,path,str(i))
                else:
                    visit(read(path),path,'$')
                scanned[path.suffix]+=1
            except (OSError,ValueError) as error:
                errors.append([str(path.relative_to(LOCAL)),str(error)])
    info = dict(files_scanned=dict(scanned), empty_files=empty_files, parse_errors=errors,
                executed_records_by_target=dict(hits), executed_records_by_format=dict(sources),
                input_aliases=sorted(input_aliases), unparsed_platform_profiles=dict(unparsed), key_counts={
                    'executed_raw':len(raw), 'executed_effective':len(effective), 'planned_effective':len(planned)})
    return raw,effective,planned,info


def audit():
    manifest = OUT/'cases.jsonl'
    summary = read(OUT/'summary.json')
    assert matrix.digest(manifest) == summary['manifest_sha256']
    rows = list(lines(manifest))
    caps = defaultdict(set)
    known_inputs = defaultdict(set)
    for r in rows:
        anno_file = Path(r['prerequisite_evidence']['cache_directory'])/'FireSim.anno.json'
        t = r['case']['target']
        caps[t].add(anno_file)
        known_inputs[input_pair(r['prerequisite_evidence']['input_sha256'])].add(t)
    no_ila_probes = {t for t,paths in caps.items() if all(
         not any(a['class'] in ILA_CLASSES for a in read(p)) for p in paths)}
    raw,effective,planned,info = historical(set(caps),no_ila_probes,known_inputs)
    seen = {}
    duplicates = []
    planned_only = []
    for r in rows:
        i, c = r['next_batch_index'], r['case']
        t,p,s = c['target'],c['platform'],c['settings']
        k = key(t,p,s,no_ila_probes,True)
        old = key(t,p,s,no_ila_probes,False)
        if old in raw:
            duplicates.append(dict(index=i, reason='previous_raw', case=c, evidence=raw[old]))
        elif k in effective:
            duplicates.append(dict(index=i, reason='previous_effective', case=c, evidence=effective[k]))
        if k in seen:
            duplicates.append(dict(index=i, reason='within_batch_effective', case=c, previous_index=seen[k]))
        if k in planned and k not in effective:
            planned_only.append(dict(index=i, case=c, evidence=planned[k]))
        seen[k]=i
    report = dict(info, manifest_sha256=summary['manifest_sha256'], row_count=len(rows),
                  no_ila_probes=sorted(no_ila_probes),
                  duplicate_counts=dict(Counter(r['reason'] for r in duplicates)),
                  duplicate_rows=len({e['index'] for e in duplicates}), duplicates=duplicates,
                  pending_plan_overlaps=len(planned_only), pending_plan_matches=planned_only)
    (OUT/'dedup-audit.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print({k:v for k,v in report.items() if k not in ('duplicates','pending_plan_matches','executed_records_by_target','unparsed_platform_profiles')}, flush=True)


if __name__ == '__main__':
    audit()
