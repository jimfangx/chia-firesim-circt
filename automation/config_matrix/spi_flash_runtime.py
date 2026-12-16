#!/usr/bin/env python3
"""Build an original-source SPI flash backend and an isolated FireSim SDK.

The three supported Chipyard SPI adapters emit *.spiflash.json beside their
FIRRTL. This tool checks that metadata against the actual PeekPoke constructor,
native header and original flash source contract, then builds the exact source
model as a host library. --build-f2-driver additionally links the normal F2
driver using the real FireSim makefiles and AWS SDK. It never opens an FPGA.
Existing source trees, frontend inventories and native products are untouched.
"""
from pathlib import Path
import argparse, hashlib, json, os, shlex, shutil, subprocess

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'automation/config_matrix/reference/spi_flash'

def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads(Path(path).read_text())

def build(args):
    source = args.elaboration.resolve()
    candidate = args.candidate.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    metadata_files = sorted(source.glob('*.spiflash.json'))
    if len(metadata_files) != 1:
        raise ValueError('Current source backend supports one original spiflash0')
    meta = load(metadata_files[0])
    assert meta['schema'] == 1 and meta['request_width'] == 11 and meta['response_width'] == 4
    assert meta['request_fields'] == dict(sck=0, cs=1, reset=2, data_lsb=3, drive_lsb=7)
    assert meta['plusarg'] == 'spiflash0' and type(meta['read_only']) is bool
    assert meta['requires_source_backend'] and meta['requires_step_one_coordinator']
    pps = [a['widgetConstructorKey'] for a in load(source / 'FireSim.anno.json')
           if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
    assert len(pps) == 1
    assert {p['name']: p['fieldWidth'] for p in pps[0]['pokes']} == {'reset': 1, meta['response']: 4}
    assert {p['name']: p['fieldWidth'] for p in pps[0]['peeks']} == {meta['request']: 11}
    header = candidate / 'FireSim-generated.const.h'
    assert meta['request'] in header.read_text() and meta['response'] in header.read_text()
    original = load(args.source_contract)
    assert original['status'] == 'source_reference_verified'
    matches = [t for t in original['targets'] if t['source_parameters'] == {
        'CAPACITY_BYTES': meta['capacity_bytes'], 'READONLY': int(meta['read_only']), 'PLUSARG': meta['plusarg']}]
    assert matches, 'No verified original source contract matches SPI parameters'
    resources = ROOT / 'generators/testchipip/src/main/resources/testchipip'
    resources = {p.name: p for p in [resources / 'vsrc/SimSPIFlashModel.sv', resources / 'vsrc/SPIFlashMemCtrl.sv',
        resources / 'vsrc/plusarg_file_mem.sv', resources / 'csrc/plusarg_file_mem.cc', resources / 'csrc/plusarg_file_mem.h']}
    assert {n: digest(p) for n, p in resources.items()} == matches[0]['source_bound_resources']
    sdk_source = ROOT / 'sims/firesim/sim/midas/src/main/cc'
    sdk = out / 'sdk'
    shutil.copytree(sdk_source, sdk, symlinks=True)
    for name in ['verilog', 'resources']:
        (out / name).symlink_to(sdk_source.parent / name, target_is_directory=True)
    peek = sdk / 'bridges/peek_poke.h'
    text = peek.read_text()
    needle = '  bool is_done();'
    assert text.count(needle) == 1 and 'is_precise_peekable' not in text
    text = text.replace(needle, needle + '''
  bool is_precise_peekable() { return simif.read(mmio_addrs.PRECISE_PEEKABLE); }
  bool has_input(std::string_view id) const {
    auto it = inputs.find(id); return it != inputs.end() && it->second.chunks == 1;
  }
  bool has_output(std::string_view id) const {
    auto it = outputs.find(id); return it != outputs.end() && it->second.chunks == 1;
  }''')
    peek.write_text(text)
    runtime = out / 'runtime'
    runtime.mkdir()
    for p in REFERENCE.iterdir():
        if p.suffix in ('.h', '.cc', '.sv'):
            shutil.copy2(p, runtime / p.name)
    config = '#pragma once\n#include "spi_flash_host_runtime.h"\n'
    config += 'inline std::vector<spi_flash_host_config> spi_flash_host_configs() { return {{'
    config += ','.join(json.dumps(meta[n]) for n in ['request', 'response', 'plusarg'])
    config += ',' + str(meta['capacity_bytes']) + ',' + str(meta['read_only']).lower() + '}}; }\n'
    (runtime / 'spi_flash_endpoints.h').write_text(config)
    generated = out / 'generated'
    generated.mkdir()
    for p in candidate.iterdir():
        if p.suffix in ('.h', '.vh'):
            shutil.copy2(p, generated / p.name)
    pins = {str(p): digest(p) for p in [Path(__file__), args.source_contract.resolve(), metadata_files[0],
             source / 'FireSim.anno.json', header] + list(resources.values())}
    pins.update({str(p): digest(p) for p in sdk_source.rglob('*') if p.is_file()})
    pins.update({str(p): digest(p) for p in REFERENCE.iterdir() if p.is_file()})
    record = {'status': 'running', 'metadata': meta, 'input_sha256': pins, 'steps': [],
              'source_contract_targets': [t['target'] for t in matches], 'fpga_opened': False,
              'scope': 'Exact original flash source backend, generated SPI metadata, isolated SDK query additions and conditional firesim_top cycle coordinator. Optional actual F2 driver link; no FPGA or whole software execution.',
              'full_matrix_complete': False}
    env = dict(os.environ)
    env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env.get('PATH', '')
    def save():
        assert all(digest(p) == h for p, h in pins.items())
        (out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
    def run(label, cmd, cwd=ROOT):
        with (out / (label + '.log')).open('w') as log:
            result = subprocess.run(list(map(str, cmd)), cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        record['steps'].append({'name': label, 'command': list(map(str, cmd)), 'returncode': result.returncode})
        save()
        if result.returncode:
            raise RuntimeError(label + ' failed; see ' + str(out / (label + '.log')))
    save()
    backend = out / 'backend'
    cmd = [ROOT / '.conda-env/bin/verilator', '--cc', '--build', '--assert', '--no-timing', '-Wno-fatal',
           '-j', str(args.jobs), '--top-module', 'FlashHostTop', '--Mdir', backend,
           '-GREADONLY=' + str(int(meta['read_only'])), '-GCAPACITY_BYTES=' + str(meta['capacity_bytes']),
           runtime / 'FlashHostTop.sv'] + [resources[n] for n in ['SimSPIFlashModel.sv', 'SPIFlashMemCtrl.sv', 'plusarg_file_mem.sv']]
    run('backend-model', cmd)
    compiler = ROOT / '.conda-env/bin/x86_64-conda-linux-gnu-c++'
    run('backend-dpi', [compiler, '-std=c++17', '-O2', '-I' + str(ROOT / '.conda-env/share/verilator/include'),
        '-I' + str(ROOT / '.conda-env/share/verilator/include/vltstd'), '-I' + str(ROOT / '.conda-env/riscv-tools/include'),
        '-c', resources['plusarg_file_mem.cc'], '-o', backend / 'plusarg_file_mem.o'])
    libraries = [backend / 'VFlashHostTop__ALL.a', backend / 'plusarg_file_mem.o', backend / 'libverilated.a']
    assert all(p.is_file() for p in libraries)
    record['backend_products'] = {str(p): digest(p) for p in libraries}
    flags = ['-DFIRESIM_SOURCE_SPI_FLASH', '-DSOURCE_FLASH_CAPACITY=' + str(meta['capacity_bytes']),
             '-DSOURCE_FLASH_READONLY=' + str(int(meta['read_only'])), '-I' + str(runtime), '-I' + str(backend),
             '-I' + str(ROOT / '.conda-env/share/verilator/include'),
             '-I' + str(ROOT / '.conda-env/share/verilator/include/vltstd')]
    record['runtime_cxx_flags'] = flags
    if args.build_f2_driver:
        row = load(candidate.parent / 'result.json')
        assert row['status'] == 'compiled' and row['platform'] == 'f2'
        fragment = ROOT / 'generators/firechip/chip/src/main/makefrag/firesim/driver.mk'
        query = out / 'query.mk'
        # All paths used in make assignments are generated absolute workspace paths.
        if any(c.isspace() for c in str(out) + str(ROOT)):
            raise ValueError('Make fragment import currently requires workspace/output paths without whitespace')
        library = ROOT / 'sims/firesim/sim/make/library.mk'
        query.write_text(f'chipyard_dir := {ROOT}\nRISCV := {ROOT}/.conda-env/riscv-tools\nGENERATED_DIR := {generated}\n'
            + f'firesim_base_dir := {ROOT}/sims/firesim/sim\nGOLDENGATE_COMPILER := circt\ninclude {fragment}\ninclude {library}\n'
            + 'query:\n' + ''.join(f'\t$(file >{out / (n + ".txt")},$({n}))\n' for n in ['DRIVER_CC', 'common_cxx_flags', 'common_ld_flags']) + '\t@:\n')
        run('driver-fragment', ['make', '-s', '-f', query, 'query'])
        driver = shlex.split((out / 'DRIVER_CC.txt').read_text())
        normal_top = str(ROOT / 'generators/firechip/chip/src/main/cc/firesim/firesim_top.cc')
        assert driver.count(normal_top) == 1
        driver = [str(runtime / 'firesim_top.cc') if p == normal_top else p for p in driver]
        driver += list(map(str, libraries))
        f2sdk = ROOT / 'sims/firesim/platforms/f2/aws-fpga-firesim-f2/sdk/userspace'
        cxx = flags + shlex.split((out / 'common_cxx_flags.txt').read_text())
        cxx += ['-O2', '-I' + str(ROOT / '.conda-env/include'), '-I' + str(f2sdk / 'include')]
        ld = shlex.split((out / 'common_ld_flags.txt').read_text())
        ld += ['-L' + str(ROOT / '.conda-env/lib'), '-Wl,-rpath,' + str(ROOT / '.conda-env/lib'),
               '-L' + str(f2sdk / 'lib'), '-lfpga_mgmt', '-lz', '-latomic']
        cmd = ['make', '-C', sdk, '--jobs=' + str(args.jobs), 'driver', 'MAIN=f2', 'PLATFORM=f2',
               'DRIVER_NAME=FireSim', 'GEN_FILE_BASENAME=FireSim-generated', 'GEN_DIR=' + str(generated),
               'OUT_DIR=' + str(out / 'driver'), 'CXX=' + str(compiler), 'CXXFLAGS=' + shlex.join(cxx),
               'LDFLAGS=' + shlex.join(ld), 'DRIVER=' + ' '.join(driver)]
        run('f2-driver', cmd)
        binary = out / 'driver/FireSim-f2'
        record['f2_driver'] = {'path': str(binary), 'sha256': digest(binary), 'executed': False}
    record.update(status='passed', all_invocations_finished=True)
    save()
    print(json.dumps({'output': str(out), 'backend_built': True, 'f2_driver_linked': 'f2_driver' in record}))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--elaboration', type=Path, required=True)
    p.add_argument('--candidate', type=Path, required=True)
    p.add_argument('--source-contract', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--build-f2-driver', action='store_true')
    a = p.parse_args()
    if a.jobs < 1:
        p.error('--jobs must be positive')
    build(a)

if __name__ == '__main__':
    main()
