from pathlib import Path
import collections,hashlib,json,re,resource,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;parent=base/'ara-original-resource-F2-baselines-20261123';tools=root/'sims/firesim/sim/goldengate-circt/tools';sys.path.insert(0,str(tools));import publication_resources
load=lambda p:json.loads(Path(p).read_text())
def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for block in iter(lambda:stream.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()
initial=parent/'product-verification.json';old=load(initial);assert old['status']=='failed_full_Ara_synthesis_RTL_consumer';assert len(old['cases'])==4 and all(c['native_resource_status']==c['SDK_status']=='passed' for c in old['cases']);assert all(digest(p)==h for p,h in old['input_sha256'].items());controls=out/'controls/verification.json';c=load(controls);assert c['status']=='passed_original_Ara_source_diagnostic_region_and_structural_controls';assert all(digest(p)==h for p,h in c['input_sha256'].items());assert all(digest(p)==h for case in c['cases'] for p,h in case['input_sha256'].items());sdk=load(parent/'sdk/verification.json');assert sdk['status']=='passed' and sdk['verified_rows']==4;original_make=root/'generators/ara/ara/hardware/Makefile';assert all('-Wno-'+rule in original_make.read_text() for rule in ['ENUMVALUE','BLKANDNBLK','COMBDLY']);pins=dict(old['input_sha256']);pins.update({str(p):digest(p) for p in [Path(__file__),initial,controls,original_make,parent/'sdk/verification.json']});record=dict(status='running',input_sha256=pins,compiler_sha256=old['compiler_sha256'],cases=[],scope='Same four actual original pragma-preserving Ara F2 native products and full original source payloads. SDK/resources already passed in parent epoch; both full physical/VERILATOR FPGATop consumers use only original Ara ENUMVALUE/BLKANDNBLK/COMBDLY rules confined to exact Ara resource physical lines, plus original13disabled SVA syntax lines. Original source Makefile and actual boundary/structural controls verified. No source/hardware edits or global diagnostic suppression; no runtime, bitstream/FPGA, otherplatform/options or fullmatrix claim.',full_matrix_complete=False)
def save():
 assert all(digest(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
for case in old['cases']:
 directory=out/case['row_id'];directory.mkdir(exist_ok=False);newcase={k:v for k,v in case.items() if k not in ['directory','consumers','physical_original_SVA_regions']};newcase.update(directory=str(directory),consumers=[]);record['cases'].append(newcase)
save()
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
primitive = root / 'sims/firesim/sim/midas/src/main/verilog/BUFGCE.v'
pins[str(primitive)] = digest(primitive)
for case in record['cases']:
    receipt = parent / 'rows' / case['row_id'] / 'result.json'
    row = load(receipt)
    candidate = receipt.parent / 'candidate'
    inputs = Path(row['input_dir'])
    directory = Path(case['directory'])
    payload = directory / 'payload'
    staged = publication_resources.stage(inputs / 'FireSim.fir', inputs / 'FireSim.anno.json', candidate, payload)
    published = payload / 'FireSim-generated.sv'
    native = candidate / 'FireSim-generated.sv'
    pins[str(payload / 'FireSim-generated.resource-payload.json')] = digest(payload / 'FireSim-generated.resource-payload.json')
    pins.update({str(payload / name): sha for name, sha in staged['outputs'].items()})
    guard = b'\n`ifndef FIRESIM\n`define FIRESIM\n`endif\n'
    regions = []
    with published.open('rb') as stream:
        initial = native.read_bytes()
        assert stream.read(len(initial)) == initial
        assert stream.read(len(guard)) == guard
        line = (initial + guard).count(b'\n') + 1
        assert not re.search(rb'^\s*`line\b', initial, re.M)
        for name in staged['verilog_units_in_publication_order']:
            content = (candidate / name).read_bytes()
            assert not re.search(rb'^\s*`line\b', content, re.M)
            assert stream.read(len(content) + 1) == content + b'\n'
            if name == 'AraBlackbox.sv':
                ara_first = line
                ara_last = line + content.count(b'\n')
                text = content.decode()
                masked = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',
                                lambda m: ''.join('\n' if c == '\n' else ' ' for c in m[0]), text, flags=re.S)
                for number, statement in enumerate(masked.split('\n'), 1):
                    clean = ' '.join(statement.split())
                    if (re.fullmatch(r'default disable iff \([!~]rst_ni\);', clean)
                            or clean == 'assert property (@(posedge clk_i) rsp_i.gnt |-> ##[1:$] rsp_i.valid)'):
                        regions.append(dict(original_line=number, published_line=line + number - 1,
                                            exact_statement=text.split('\n')[number - 1]))
            line += content.count(b'\n') + 1
        assert not stream.read(1)
    assert len(regions) == 13
    config = directory / 'physical-original-SVA.vlt'
    config.write_text('`verilator_config\n' + ''.join('lint_off -rule UNSUPPORTED -file '
                      + json.dumps(str(published)) + ' -lines ' + str(r['published_line']) + '\n' for r in regions))
    with config.open('a') as stream:
        for rule in ['ENUMVALUE', 'BLKANDNBLK', 'COMBDLY']:
            stream.write('lint_off -rule ' + rule + ' -file ' + json.dumps(str(published)) + ' -lines ' + str(ara_first) + '-' + str(ara_last) + '\n')
    case['original_Ara_diagnostic_region'] = dict(first_line=ara_first, last_line=ara_last, rules=['ENUMVALUE', 'BLKANDNBLK', 'COMBDLY'])
    pins[str(config)] = digest(config)
    case['physical_original_SVA_regions'] = regions
    save()
    for mode in ['verilator', 'physical']:
        command = [str(root / '.conda-env/bin/verilator'), str(config),
                   '--lint-only', '--no-assert', '--no-timing', '--unroll-count', '1024',
                   '--unroll-stmts', '100000', '--top-module', 'FPGATop', '-Wno-fatal',
                   '-DSYNTHESIS', *(['-UVERILATOR'] if mode == 'physical' else []),
                   '-I' + str(payload), '-I' + str(candidate), str(published), str(primitive)]
        consumer = dict(source_profile=mode, command=command, status='running')
        case['consumers'].append(consumer)
        save()
        logpath = directory / (mode + '-full-synthesis-lint.log')
        with logpath.open('w') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
        text = logpath.read_text()
        consumer.update(status='passed' if run.returncode == 0 else 'failed', returncode=run.returncode,
                        log_sha256=digest(logpath), error_lines=[l for l in text.splitlines() if l.startswith('%Error')],
                        warning_categories=dict(collections.Counter(re.findall(r'%Warning-([A-Z0-9_]+)', text))))
        print(case['target'], mode, consumer['status'], consumer['error_lines'], flush=True)
        if run.returncode:
            record['status'] = 'failed_full_Ara_synthesis_RTL_consumer'
            save()
            raise SystemExit(run.returncode)
        save()
record['status'] = 'passed_all_four_original_Ara_F2_both_full_RTL_consumers_with_original_source_diagnostic_profile'
save()
print(record['status'], flush=True)
