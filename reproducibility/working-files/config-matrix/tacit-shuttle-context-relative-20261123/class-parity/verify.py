from pathlib import Path
import hashlib
import json
import sys
import zipfile

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
from classfile_inventory import Reader

D = lambda data: hashlib.sha256(data).hexdigest()
proofpath = out.parent / 'original/frontend-build.json'
proof = json.loads(proofpath.read_text())


def class_parts(data):
    r = Reader(data)
    header = r.take(8)
    count = r.u2()
    pool = [None] * count
    start = r.position
    index = 1
    while index < count:
        tag = r.u1()
        if tag == 1:
            pool[index] = r.take(r.u2()).decode('utf-8', errors='replace')
        elif tag in [7, 8, 16, 19, 20]:
            r.take(2)
        elif tag in [3, 4, 9, 10, 11, 12, 17, 18]:
            r.take(4)
        elif tag in [5, 6]:
            r.take(8)
            index += 1
        elif tag == 15:
            r.take(3)
        else:
            raise ValueError(tag)
        index += 1
    cp = data[start:r.position]
    metadata = []

    def attributes(reader, method=None):
        result = []
        for _ in range(reader.u2()):
            name = pool[reader.u2()]
            payload = reader.take(reader.u4())
            if name == 'Code':
                code = Reader(payload)
                max_stack, max_locals = code.u2(), code.u2()
                instructions = code.take(code.u4())
                exceptions = code.take(8 * code.u2())
                nested = attributes(code, method)
                assert code.position == len(payload)
                result.append((name, dict(max_stack=max_stack, max_locals=max_locals,
                                         instructions_sha256=D(instructions),
                                         exception_table_sha256=D(exceptions), attributes=nested)))
            elif name == 'LineNumberTable' and method is not None:
                debug = Reader(payload)
                entries = [(debug.u2(), debug.u2()) for _ in range(debug.u2())]
                assert debug.position == len(payload)
                metadata.append(dict(method=method, entries=entries))
                result.append((name, 'JVM_debug_line_numbers_only'))
            else:
                result.append((name, D(payload)))
        return result

    access, this, parent = r.u2(), r.u2(), r.u2()
    interfaces = r.take(2 * r.u2())

    def members():
        result = []
        for _ in range(r.u2()):
            flags, name, descriptor = r.u2(), r.u2(), r.u2()
            key = str(pool[name]) + str(pool[descriptor])
            result.append((flags, name, descriptor, attributes(r, key)))
        return result

    fields, methods = members(), members()
    extra = attributes(r)
    assert r.position == len(data)
    return dict(header=D(header), constant_pool_count=count, raw_constant_pool_sha256=D(cp),
                access=access, this=this, parent=parent, interfaces=D(interfaces),
                fields=fields, methods=methods, attributes=extra), metadata


assert D(Path(proof['base']).read_bytes()) == proof['base_sha256']
assert D(Path(proof['frontend']).read_bytes()) == proof['frontend_sha256']
changes = []
same = 0
with zipfile.ZipFile(proof['base']) as old, zipfile.ZipFile(proof['frontend']) as new:
    assert old.namelist() == new.namelist()
    for name in old.namelist():
        a, b = old.read(name), new.read(name)
        if a == b:
            same += 1
            continue
        assert name == 'shuttle/exu/ShuttleCore.class', name
        sa, ma = class_parts(a)
        sb, mb = class_parts(b)
        assert sa == sb, 'Non-debug class content changed'
        assert [x['method'] for x in ma] == [x['method'] for x in mb]
        different = [(a, b) for a, b in zip(ma, mb) if a != b]
        assert len(different) == 2, different
        changes.append(dict(entry=name, original_sha256=D(a), recompiled_sha256=D(b),
                            equal_semantic_class_parts=sa, differing_debug_line_tables=different))
assert len(changes) == 1
record = dict(status='passed_original_source_JAR_identity_except_two_JVM_debug_line_tables',
              input_sha256={str(p): D(p.read_bytes()) for p in [Path(__file__), proofpath, Path(proof['base']), Path(proof['frontend'])]},
              byte_identical_JAR_entries=same, changed_entries=[x['entry'] for x in changes], changes=changes,
              scope='Exact canonical Shuttle/Tacit source reconciliation: all constant-pool bytes, executable method instructions, fields, exception tables, stack maps and every other class attribute unchanged. Only two JVM LineNumberTables differ; these are recorded in full. All56523other JAR entries byte-identical. Actual generated hardware parity and context-only repair still required; no native/SDK/runtime claim.',
              full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], same, 'byte-identical entries', flush=True)
