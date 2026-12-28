"""Compile isolated faulty C libraries and require the Linux application to detect each one.

Use only a trusted local build. The driver invokes cc and a copy of the supplied
executable. All source edits, library replacements and launches use temporary copies.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

from orbit_build_checks import digest, require, write_json
from qualify_orbit import unique

# Name, source, single substitution, affected case and required diagnostic.
FAULTS = [
    ('version', 'extension.c', '{1, &provider', '{2, &provider', 'B09', 'incompatible extension interface'),
    ('entry', 'extension.c', 'orbit_extension_v1', 'orbit_extension_v2', 'B09', 'missing orbit_extension_v1'),
    ('visibility', 'extension.c', 'int orbit_private_invoke', 'EXPORTED int orbit_private_invoke', 'B09', 'internal symbol exported'),
    ('alignment', 'provider.h', '{sizeof(Record), alignment', '{sizeof(Record), alignment + 1', 'B09', 'unexpected 64-bit record'),
    ('truncation', 'provider.h', 'out->number = source->number', 'out->number = (uint32_t)source->number', 'B09', 'record round trip'),
    ('sum', 'provider.h', 'sums.integers += integers[pos]', 'sums.integers += integers[pos] + 1', 'B09', 'mixed arguments'),
    ('swapped', 'provider.h', 'integers[pos] != pos + 1 || ', '', 'B09', 'undetected argument swap'),
    ('quad', 'provider.h', 'base + 3', 'base + 4', 'B09', 'four-float return'),
    ('guard', 'provider.h', 'if (capacity < length) return 1;', 'if (capacity < length) { out[0] = 0; return 1; }', 'B09', 'binary buffer'),
    ('release', 'provider.h', '++counts->released;', 'counts->released += 2;', 'B09', 'producer ownership'),
    ('callback', 'provider.h', 'slot->context, value)', 'slot->context, value + 1)', 'B09', 'synchronous callback'),
    ('unregister', 'provider.h', 'value) : -1;', 'value) : 0;', 'B09', 'callback survived unregister'),
    ('exception', 'extension.c', 'return callback(context, value);', 'return value ? 18 : callback(context, value);', 'B10', 'exception status'),
    ('retry', 'extension.c', 'return callback(context, value);', 'return value ? callback(context, value) : 43;', 'B10', 'post-exception recovery'),
]


def trial(binary, cwd, case, path, diagnostic=None):
    command = [str(binary), "--suite", "full", "--case", case, "--report", str(path)]
    result = sp.run(command, cwd=cwd, stdin=sp.DEVNULL, capture_output=True, timeout=30)
    require(result.returncode == (1 if diagnostic else 0), f"Unexpected exit {result.returncode} for {path.name}")
    doc = json.loads(path.read_bytes(), object_pairs_hook=unique)
    row, = doc["cases"]
    require(doc["selection"] == row["id"] == case and doc["running"] is False,
            f"Wrong case or incomplete report in {path.name}")
    require(row["status"] == ("fail" if diagnostic else "pass") and
            (not diagnostic or diagnostic in row["observed"]), f"Unexpected result in {path.name}: {row}")
    return command, row["observed"]


def exercise(source, app, out):
    require(sys.platform == "linux", "The library compiler flags require Linux")
    originals = [app / "orbit", app / "liborbit_extension.so"]
    before = [digest(file) for file in originals]
    out.mkdir(parents=True)
    records = []
    with tempfile.TemporaryDirectory(prefix="Orbit extension ") as scratch:
        work = Path(scratch)
        binary, library = [work / file.name for file in originals]
        shutil.copy2(originals[0], binary)
        for name, file, old, new, case, expected in FAULTS:
            folder = work / name
            shutil.copytree(source / "core/abi", folder)
            target = folder / file
            text = target.read_text(encoding="utf-8")
            require(text.count(old) == 1, f"Source changed for {name}")
            target.write_text(text.replace(old, new), encoding="utf-8")
            compiler = ["cc", "-std=c11", "-O2", "-fPIC", "-fvisibility=hidden", "-shared",
                        "extension.c", "-o", str(library)]
            sp.run(compiler, cwd=folder, check=True, timeout=60)
            command, actual = trial(binary, folder, case, out / f"{name}.json", expected)
            records.append(dict(name=name, file=file, before=old, after=new, case=case, expected=expected,
                                observed=actual, compiler=compiler, invocation=command,
                                source_sha256=digest(target), library_sha256=digest(library)))
        shutil.copy2(originals[1], library)
        for case in ("B09", "B10"):
            trial(binary, work, case, out / f"recovered-{case}.json")
        require(before == [digest(file) for file in originals] == [digest(binary), digest(library)],
                "The local build changed during the tests")
        write_json(out / "results.json", dict(binary=before[0], restored=before[1], trials=records))
        print(len(records), "broken libraries detected and both cases recovered")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Reviewed Orbit source root")
    parser.add_argument("app", type=Path, help="Directory holding the Linux executable and library")
    parser.add_argument("output", type=Path, help="New evidence directory")
    args = parser.parse_args()
    exercise(args.source.resolve(strict=True), args.app.resolve(strict=True), args.output.resolve())
