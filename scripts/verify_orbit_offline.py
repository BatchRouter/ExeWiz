"""Rebuild Orbit Lab on Linux without network interfaces beyond loopback.

Use a trusted checkout, an installed compiler and CMake, the three original
dependency archives, a reviewed EWZ CLI and a new output directory. Example:

python3 scripts/verify_orbit_offline.py --ewiz /path/to/ewiz --raylib raylib.tar.gz \
    --sqlite sqlite-amalgamation.zip --mbedtls mbedtls.tar.bz2 --output /tmp/offline-run

The ordinary source export runs first. The same recipe runs in a newly
extracted source package. Only headless checks that need no IP connectivity run.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess as sp
import sys
import tarfile
import tempfile
import time
from zipfile import ZipFile

import orbit_children
from orbit_build_checks import (digest, export_head, fingerprint, inspect_native, require,
                                reviewed_sources, verify_archive, write_json)


def verify_dependency(cmake, archive):
    pins = re.findall(r"URL_HASH\s+SHA256=([a-f0-9]{64})\b", cmake.read_text())
    require(pins == [digest(archive)], f"Unexpected dependency archive for {cmake.name}")
    return pins[0]


def run(*argv):
    print(json.dumps([str(a) for a in argv]), flush=True)
    sp.run(argv, check=True, timeout=1800)


def isolated(args, out, old_namespace):
    namespace = os.readlink("/proc/self/ns/net")
    interfaces = [name for _, name in socket.if_nameindex()]
    require(old_namespace != namespace and interfaces == ["lo"], "Expected an isolated network namespace")
    with tempfile.TemporaryDirectory(prefix="Offline Orbit ") as folder:
        root = Path(folder)
        source = root / "ordinary source"
        revision, pin = export_head(source)
        inventory = reviewed_sources(source, pin, out)
        info = dict(revision=revision, package_sha256=pin, namespace=namespace, interfaces=interfaces,
                    raylib=verify_dependency(source / "desktop/CMakeLists.txt", args.raylib),
                    sqlite=verify_dependency(source / "core/sqlite.cmake", args.sqlite),
                    mbedtls=verify_dependency(source / "core/tls.cmake", args.mbedtls))
        write_json(out / "inputs.json", info)
        with tarfile.open(args.raylib) as raylib:
            raylib.extractall(root / "raylib", filter="data")
        with ZipFile(args.sqlite) as sqlite:
            sqlite.extractall(root / "sqlite")
        with tarfile.open(args.mbedtls) as mbedtls:
            mbedtls.extractall(root / "mbedtls", filter="data")
        tls, = (root / "mbedtls").iterdir()
        ray, = (root / "raylib").iterdir()
        db, = (root / "sqlite").iterdir()
        require((ray / "CMakeLists.txt").is_file() and (db / "sqlite3.c").is_file()
                and (tls / "library/ssl_tls.c").is_file(), "Missing sources")
        dependencies = (fingerprint(ray), fingerprint(db), fingerprint(tls))
        worker = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(ray), str(db), str(tls)]
        write_json(out / "source.json", inventory)
        sp.run([*worker, out / "direct"], cwd=source, check=True, timeout=1800)
        ewz = out / "Orbit-cpp.ewz"
        run(args.ewiz, "lab", "pack-project", source, ewz)
        verify_archive(ewz, inventory, pin)
        recipe = out / "recipe.json"
        write_json(recipe, {"build": [], "run": [*worker, str(out / "packaged")]})
        run(args.ewiz, "lab", "run-project", ewz, "--sha256", pin, "--recipe", recipe)
        require(dependencies == (fingerprint(ray), fingerprint(db), fingerprint(tls)), "Dependency sources changed")
        direct, packaged = [json.loads((out / side / "result.json").read_text())
                            for side in ("direct", "packaged")]
        require(direct["storage"] == packaged["storage"], "Storage check results differ")
        info.update(status="pass", identical_binary=direct["native"] == packaged["native"],
                    identical_extension=digest(out / "direct/liborbit_extension.so") ==
                    digest(out / "packaged/liborbit_extension.so"))
        write_json(out / "comparison.json", info)


def build(ray, db, tls, out):
    # Mbed TLS runs Python during configuration. Keep its source tree immutable.
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    out.mkdir()
    start = time.monotonic()
    sources = json.loads((out.parent / "source.json").read_text())
    require(fingerprint(Path.cwd()) == sources, "Wrong source tree")
    with tempfile.TemporaryDirectory(prefix="New CMake tree ") as folder:
        run("cmake", "-S", "desktop", "-B", folder, "-DFETCHCONTENT_FULLY_DISCONNECTED=ON",
            "-DFETCHCONTENT_SOURCE_DIR_RAYLIB=" + str(ray), "-DFETCHCONTENT_SOURCE_DIR_ORBIT_SQLITE=" + str(db),
            "-DFETCHCONTENT_SOURCE_DIR_ORBIT_MBEDTLS=" + str(tls))
        run("cmake", "--build", folder, "--target", "orbit", "orbit_storage_test", "orbit_children_test", "--parallel", "2")
        run("ctest", "--test-dir", folder, "-R", "^orbit_(storage|children)_test$", "--no-tests=error", "--output-on-failure")
        app = out / "orbit"
        shutil.copy2(Path(folder) / "orbit", app)
        shutil.copy2(Path(folder) / "liborbit_extension.so", out)
        for case in ("B09", "B10", "P01", "P02"):
            run(app, "--suite", "full", "--case", case, "--report", out / (case + ".json"))
            row, = json.loads((out / (case + ".json")).read_bytes())["cases"]
            require(row["id"] == case and row["status"] == "pass", f"Missing {case} result")
        orbit_children.exercise(app, out / "children.json")
        shutil.copytree(Path(folder) / "assets", out / "assets")
        native = inspect_native(app)
        require(sp.check_output([app, "--count", "41", "add"], timeout=10) == b"42\n", "Tally mismatch")
        run(app, "--suite", "full", "--case", "S10", "--report", out / "storage.json")
        storage, = json.loads((out / "storage.json").read_text())["cases"]
        require(storage["id"] == "S10" and storage["status"] == "pass", "Missing SQLite result")
        require(fingerprint(Path.cwd()) == sources, "Build modified input")
        write_json(out / "result.json", dict(native=native, storage=storage, elapsed=time.monotonic()-start))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ewiz", "raylib", "sqlite", "mbedtls", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--namespace", help=argparse.SUPPRESS)
    args = parser.parse_args()
    require(sys.platform == "linux", "Requires Linux user and network namespaces")
    out = args.output.resolve()
    if args.namespace:
        isolated(args, out, args.namespace)
        return
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (out / "offline.log").open("wb") as stream:
        sp.run(["unshare", "--user", "--map-current-user", "--net", "--", sys.executable,
                "-B", str(Path(__file__).resolve()), *sys.argv[1:], "--namespace",
                os.readlink("/proc/self/ns/net")], stdout=stream, stderr=sp.STDOUT, check=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        build(*map(Path, sys.argv[2:]))
    else:
        main()
