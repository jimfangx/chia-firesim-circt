#!/usr/bin/env python3
"""Discover Config subclasses throughout a frontend JAR without initializing them.

This is a declaration inventory. A public constructor does not prove that a
Config describes a complete target, or that any particular composition works.
Unresolved superclass chains remain explicit rather than becoming exclusions.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zipfile


class Reader:
    def __init__(self, data):
        self.data = data
        self.position = 0

    def take(self, length):
        end = self.position + length
        if end > len(self.data):
            raise ValueError("truncated Java class")
        result = self.data[self.position:end]
        self.position = end
        return result

    def u1(self):
        return self.take(1)[0]

    def u2(self):
        return struct.unpack(">H", self.take(2))[0]

    def u4(self):
        return struct.unpack(">I", self.take(4))[0]


def read_class(data):
    r = Reader(data)
    if r.u4() != 0xCAFEBABE:
        raise ValueError("invalid Java class magic")
    r.take(4)  # Minor and major version.
    pool = [None] * r.u2()
    index = 1
    while index < len(pool):
        tag = r.u1()
        if tag == 1:
            pool[index] = r.take(r.u2()).decode("utf-8", errors="replace")
        elif tag == 7:
            pool[index] = r.u2()
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            r.take(4)
        elif tag in (5, 6):
            r.take(8)
            index += 1
        elif tag in (8, 16, 19, 20):
            r.take(2)
        elif tag == 15:
            r.take(3)
        else:
            raise ValueError("unknown Java constant-pool tag " + str(tag))
        index += 1
    access, name, parent = r.u2(), r.u2(), r.u2()
    r.take(2 * r.u2())  # Interfaces cannot extend the Config class.

    def attributes():
        result = {}
        for _ in range(r.u2()):
            attribute_name = pool[r.u2()]
            result[attribute_name] = r.take(r.u4())
        return result

    for _ in range(r.u2()):
        r.take(6)
        attributes()
    constructors = []
    for _ in range(r.u2()):
        flags, method, descriptor = r.u2(), r.u2(), r.u2()
        if pool[method] == "<init>" and flags & 1:
            constructors.append(pool[descriptor])
        attributes()
    extra = attributes()
    if r.position != len(data):
        raise ValueError("unconsumed Java class bytes")
    source = extra.get("SourceFile")
    return {
        "internal_name": pool[pool[name]],
        "superclass": pool[pool[parent]] if parent else None,
        "abstract": bool(access & 0x400),
        "synthetic": bool(access & 0x1000),
        "public_constructors": constructors,
        "noarg": "()V" in constructors,
        "source_file": pool[struct.unpack(">H", source)[0]] if source else None,
    }


def inventory(jar):
    base = "org/chipsalliance/cde/config$Config"
    classes = {}
    with zipfile.ZipFile(jar) as archive:
        for entry in archive.infolist():
            if not entry.filename.endswith(".class") or entry.filename.startswith("META-INF/"):
                continue
            try:
                row = read_class(archive.read(entry))
            except ValueError as error:
                raise ValueError(entry.filename + ": " + str(error)) from error
            name = row["internal_name"]
            if name in classes:
                raise ValueError("duplicate class: " + name)
            classes[name] = row
    if base not in classes:
        raise ValueError("frontend does not contain the CDE Config base class")
    resolved = {base: True, "java/lang/Object": False}

    def derives(name, visiting=None):
        if name in resolved:
            return resolved[name]
        if name is None or name not in classes:
            return None
        visiting = set() if visiting is None else visiting
        if name in visiting:
            raise ValueError("cyclic superclass chain: " + name)
        result = derives(classes[name]["superclass"], visiting | {name})
        resolved[name] = result
        return result

    configs, unresolved = [], []
    for name, row in sorted(classes.items()):
        result = derives(name)
        if result and name != base:
            row = dict(row, name=name.replace("/", "."),
                       generated=bool(row["synthetic"] or "$anon" in name or "$lambda" in name),
                       top_level="$" not in name)
            configs.append(row)
        elif result is None:
            unresolved.append(name)
    declared = [row for row in configs if not row["generated"]]
    return {
        "schema": 1,
        "frontend": str(Path(jar).resolve()),
        "frontend_sha256": hashlib.sha256(Path(jar).read_bytes()).hexdigest(),
        "classes_scanned": len(classes),
        "configs": configs,
        "declared_config_count": len(declared),
        "declared_public_noarg_concrete_count": sum(
            row["noarg"] and not row["abstract"] for row in declared),
        "declared_package_counts": dict(Counter(
            row["name"].rsplit(".", 1)[0] for row in declared)),
        "unresolved_superclass_chains": unresolved,
        "scope": "All class entries in this pinned frontend, including named nested Config classes. "
                 "Declaration discovery only: target eligibility, composition choices and "
                 "source configurations absent from this frontend still require an audit.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.frontend)
    result["scanner_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in [
        "classes_scanned", "declared_config_count", "declared_public_noarg_concrete_count"]}))


if __name__ == "__main__":
    main()
