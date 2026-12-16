#!/usr/bin/env python3
"""Create an isolated SDK with source-backend PeekPoke queries and wide-poke fix.

Active matrix sweeps pin the canonical SDK. This overlay preserves that source
and writes a separately auditable SDK copy for host-model integrations. The
multiword poke uses GMP's matching deallocator for mpz_export's temporary
buffer, including custom GMP allocation hooks. Its MMIO behavior is unchanged.
"""
from pathlib import Path
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def copy_sdk(output, source=None):
    source = (ROOT / 'sims/firesim/sim/midas/src/main/cc' if source is None else Path(source)).resolve()
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('Refusing to replace an SDK: ' + str(output))
    pins = {str(p): digest(p) for p in source.rglob('*') if p.is_file()}
    shutil.copytree(source, output, symlinks=True)
    header = output / 'bridges/peek_poke.h'
    text = header.read_text()
    needle = '  bool is_done();'
    assert text.count(needle) == 1 and 'is_precise_peekable' not in text
    text = text.replace(needle, needle + '''
  bool is_precise_peekable() { return simif.read(mmio_addrs.PRECISE_PEEKABLE); }
  uint32_t input_chunks(std::string_view id) const {
    auto it = inputs.find(id); return it == inputs.end() ? 0 : it->second.chunks;
  }
  uint32_t output_chunks(std::string_view id) const {
    auto it = outputs.find(id); return it == outputs.end() ? 0 : it->second.chunks;
  }''')
    header.write_text(text)
    implementation = output / 'bridges/peek_poke.cc'
    text = implementation.read_text()
    needle = '''    simif.write(it->second.address + (i * sizeof(uint32_t)),
                i < size ? data[i] : 0);
  }
}'''
    assert text.count(needle) == 1 and '__source_backend_free_export' not in text
    text = text.replace(needle, '''    simif.write(it->second.address + (i * sizeof(uint32_t)),
                i < size ? data[i] : 0);
  }
  if (data) {
    void (*__source_backend_free_export)(void *, size_t) = nullptr;
    mp_get_memory_functions(nullptr, nullptr, &__source_backend_free_export);
    __source_backend_free_export(data, size * sizeof(uint32_t));
  }
}''')
    implementation.write_text(text)
    assert all(digest(p) == h for p, h in pins.items()), 'Source SDK changed while copying'
    changed = {str(p.relative_to(output)): digest(p) for p in [header, implementation]}
    for p in source.rglob('*'):
        if p.is_file() and str(p.relative_to(source)) not in changed:
            assert digest(output / p.relative_to(source)) == pins[str(p)]
    record = {'status': 'prepared', 'source': str(source), 'sdk': str(output),
              'tool_sha256': digest(__file__), 'input_sha256': pins,
              'changed_files': changed, 'source_unchanged': True,
              'scope': 'Isolated SDK: PeekPoke precise/chunk queries and matching GMP free for multiword poke. Runtime verification is separate.'}
    (output.parent / (output.name + '-overlay.json')).write_text(json.dumps(record, indent=2) + '\n')
    return record
