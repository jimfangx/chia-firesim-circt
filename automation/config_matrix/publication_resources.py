#!/usr/bin/env python3
"""Stage an audited RTL/resource payload without editing the pinned publisher.

SV compilation units retain their original list order. C/C++ units stay in a
separate source list; include headers accompany both kinds of consumers.
Production publisher/cache and metasim build integration remain separate.
"""
import argparse
import json
from pathlib import Path
import shutil

from verify_blackboxes import digest
from verify_resource_headers import audit, HEADER_SUFFIXES


def stage(source, annotations, candidate, output, base='FireSim-generated'):
    candidate, output = Path(candidate).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('Choose a new resource payload directory')
    verification = audit(source, annotations, candidate)
    if verification['status'] != 'passed':
        raise ValueError('Unresolved native resources: ' + json.dumps(verification['errors']))
    listing = candidate / 'firrtl_black_box_resource_files.f'
    verilog, cpp, headers, auxiliary = [], [], [], []
    for line in listing.read_text().splitlines() if listing.exists() else []:
        if not line.strip():
            continue
        path = Path(line.strip())
        if not path.is_absolute():
            path = candidate / path
        if path.is_symlink() or path.resolve().parent != candidate:
            raise ValueError('Resource unit escapes candidate: ' + str(path))
        path = path.resolve()
        if path.suffix in {'.v', '.sv'}:
            verilog.append(path)
        elif path.suffix in {'.c', '.cc', '.cpp', '.cxx'}:
            cpp.append(path)
        elif path.suffix in HEADER_SUFFIXES:
            headers.append(path)
        elif path.suffix == '.conf':
            # Vortex exports custom.mems.conf with its generated memory
            # configuration. Retain it as an asset, never as source code.
            auxiliary.append(path)
        else:
            raise ValueError('Unclassified compilation-unit resource: ' + str(path))
    headers.extend(Path(item['path']) for item in verification['header_only_resources'].values())
    headers = list(dict.fromkeys(headers))
    resources = verilog + cpp + headers + auxiliary
    if len({p.name for p in resources}) != len(resources):
        raise ValueError('Duplicate resource basename')
    reserved = {base + suffix for suffix in ['.sv', '.dpi-sources.f', '.resource-payload.json']}
    if any(p.name in reserved for p in resources):
        raise ValueError('Resource collides with published collateral')
    pins = dict(verification['input_sha256'])
    pins.update({str(p): digest(p) for p in resources})
    pins[str(candidate / (base + '.sv'))] = digest(candidate / (base + '.sv'))
    output.mkdir(parents=True)
    rtl = output / (base + '.sv')
    with rtl.open('wb') as stream:
        stream.write((candidate / (base + '.sv')).read_bytes())
        for path in verilog:
            stream.write(path.read_bytes())
            stream.write(b'\n')
    for path in cpp + headers + auxiliary:
        shutil.copyfile(path, output / path.name)
        if digest(output / path.name) != pins[str(path)]:
            raise RuntimeError('Resource copy changed bytes: ' + str(path))
    dpi = output / (base + '.dpi-sources.f')
    dpi.write_text(''.join(p.name + '\n' for p in cpp))
    if not all(digest(p) == h for p, h in pins.items()):
        raise RuntimeError('Native resource changed during staging')
    record = {
        'status': 'staged_audited_resource_payload', 'input_sha256': pins,
        'tool_sha256': digest(__file__),
        'resource_audit_tool_sha256': verification['verification_tool_sha256'],
        'verilog_units_in_original_order': [p.name for p in verilog],
        'separate_c_cpp_units': [p.name for p in cpp],
        'include_headers': [p.name for p in headers],
        'auxiliary_resources': [p.name for p in auxiliary],
        'outputs': {p.name: digest(p) for p in [rtl, dpi] +
                    [output / p.name for p in cpp + headers + auxiliary]},
        'scope': 'Isolated RTL/resource payload only. C/C++ sources are never '
                 'concatenated into SystemVerilog; audited headers and C/C++ '
                 'sources are copied exactly. Production cache/receipt and '
                 'metasim source-list integration, conditional include closure, '
                 'SDK and FPGA correctness are separate checks.',
        'full_matrix_complete': False}
    (output / (base + '.resource-payload.json')).write_text(json.dumps(record, indent=2) + '\n')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--annotations', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = stage(args.source, args.annotations, args.candidate, args.output)
    print(result['status'], 'SV units', len(result['verilog_units_in_original_order']),
          'C/C++ units', len(result['separate_c_cpp_units']),
          'headers', len(result['include_headers']))
