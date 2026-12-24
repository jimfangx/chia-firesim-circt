from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, os, re, resource, shutil, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
base = root / '.local/config-matrix/spi-peekpoke-transport-20261122'
source = root / '.local/config-matrix/spi-flash-host-source-20261122'
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
env = dict(os.environ)
env['PATH'] = str(root / '.conda-env/bin') + ':' + env.get('PATH', '')
assert load(source / 'verification.json')['status'] == 'passed'
assert load(base / 'traces.json')['status'] == 'passed'
native = base / 'obj-ro256m'
shared = [native / n for n in ['VTransportTop__ALL.a', 'verilated.o', 'verilated_threads.o']]
sdk = root / 'sims/firesim/sim/midas/src/main/cc'
production = [out / 'bridges/peek_poke.cc', sdk / 'core/widget.cc', sdk / 'core/timing.cc']
inputs = [out / 'transport.cpp', out / 'source_flash.h', out / 'spi_flash_cycle_coordinator.h', out / 'bridges/peek_poke.h', sdk / 'bridges/peek_poke.cc', sdk / 'bridges/peek_poke.h', *production, Path(__file__),
          source / 'verification.json', base / 'traces.json', base / 'widget-build.json',
          base / 'core-emit.json', base / 'TransportTop.sv', base / 'widget.sv',
          base / 'native/post-fame-model-graph-boundary.sv'] + shared
pins = {str(p): digest(p) for p in inputs}
record = {'status': 'running', 'started_utc': datetime.now(timezone.utc).isoformat(),
          'input_sha256': pins, 'cases': [], 'all_invocations_finished': False,
          'scope': 'Reusable SPI coordinator calls actual PeekPoke driver .cc and real native AXI+FAME hardware, full6601-frame original flash source traces in both parameter modes. Only simif platform transport is provided by the native RTL fixture; unused stream/run methods reject. Private header adds nonblocking precision and port-existence queries; original SDK and RTL unmodified. Production firesim_top factory/build integration remains pending.',
          'full_matrix_complete': False}

def save():
    assert all(digest(p) == h for p, h in pins.items())
    (out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')

save()
for mode in load(source / 'verification.json')['cases']:
    name = mode['name']
    old = source / ('obj-' + name)
    extra = [old / n for n in ['VFlashHostTop__ALL.a', 'plusarg_file_mem.o', 'verilated_dpi.o']]
    trace = base / (name + '-pins.txt')
    for p in extra + [trace, Path(mode['initial_image_path'])]:
        pins[str(p)] = digest(p)
    binary = out / ('transport-' + name)
    cmd = [str(root / '.conda-env/bin/x86_64-conda-linux-gnu-c++'), '-std=c++17', '-O2',
           '-I' + str(out), '-I' + str(sdk), '-I' + str(native), '-I' + str(old),
           '-I' + str(root / '.conda-env/share/verilator/include'),
           '-I' + str(root / '.conda-env/share/verilator/include/vltstd'),
           str(out / 'transport.cpp'), *map(str, production), str(shared[0]), *map(str, extra[:2]),
           *map(str, shared[1:]), str(extra[2]), '-pthread', '-latomic', '-lgmp', '-o', str(binary)]
    case = {'name': name, 'compile_command': cmd, 'runs': []}
    record['cases'].append(case)
    save()
    with (out / (name + '-build.log')).open('w') as log:
        result = subprocess.run(cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
    case['build_returncode'] = result.returncode
    save()
    assert result.returncode == 0
    case['binary_sha256'] = digest(binary)
    for label, flags in [('positive', []), ('bad-early-step', ['+bad-early-step']),
                         ('bad-response-delay', ['+bad-response-delay'])]:
        image = out / (name + '-' + label + '-image.bin')
        shutil.copy2(mode['initial_image_path'], image)
        cmd = [str(binary), '+spiflash0=' + str(image), '+pins=' + str(trace)] + flags
        logpath = out / (name + '-' + label + '.log')
        with logpath.open('w') as log:
            result = subprocess.run(cmd, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
        text = logpath.read_text()
        run = {'name': label, 'command': cmd, 'returncode': result.returncode,
               'log_sha256': digest(logpath), 'final_image_sha256': digest(image)}
        case['runs'].append(run)
        save()
        if label == 'positive':
            assert result.returncode == 0, text[-4000:]
            match = re.search(r'^\{.*\}$', text, re.M)
            assert match
            case['coverage'] = json.loads(match[0])
            gold = next(c for c in load(base / 'traces.json')['cases'] if c['name'] == name)
            assert digest(image) == gold['final_image_sha256']
            case['persisted_image_matches_original_source_trace'] = True
        else:
            assert result.returncode != 0 and 'SPI PeekPoke transport:' in text, text[-4000:]
        print(name, label, result.returncode, case.get('coverage'), flush=True)
        save()
record.update(status='passed', all_invocations_finished=True,
              finished_utc=datetime.now(timezone.utc).isoformat())
save()
