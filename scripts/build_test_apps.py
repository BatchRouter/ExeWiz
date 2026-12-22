"""Build folders of runnable EWZ examples, verified results and local test logs."""

import argparse
import csv
import re
import shutil
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from check_source import PINS, CSHARP, SUM
from check_suite import validate_report
from collect_suite_reports import verify_graphics
from export_research import checked_samples

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"rust": "Rust", "c": "C", "cpp": "C++", "go": "Go", "csharp": "C#",
             "java": "Java", "js": "JavaScript", "python": "Python"}
HISTORY = ROOT / "research/results/7cd31c7.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def hosted(history, lang, sha):
    hosted_sha = history["package_sha256"][lang]
    result = {"revision": history["revision"], "package_sha256": hosted_sha, "language": lang,
              "same_package": sha == hosted_sha}
    for mode in ("desktop", "headless"):
        result[mode + "_run"] = history[mode + "_run"]
        result[mode] = {}
        for host, rows in history[mode].items():
            matches = [row for row in rows if row["language"] == lang]
            if not matches and lang == "java" and host in ("macos-x64", "windows-arm64"):
                result[mode][host] = {"unavailable": "No Java Native Image build on this host"}
                continue
            row, = matches
            result[mode][host] = row
    return result


def pack(ewiz, root, work):
    for command, kind, pins in (("pack", "Tally", "SHA256SUMS"),
                                ("pack-suite", "Suite", "SUITE-SHA256SUMS")):
        staging = work / kind
        subprocess.run([ewiz, "lab", command, staging], timeout=60, check=True)
        reference = (ROOT / "sdk/conformance" / pins).read_text(encoding="utf-8")
        for filename, data in checked_samples(staging, reference):
            lang = Path(filename).stem.removeprefix(kind + "-")
            (root / LANGUAGES[lang] / filename).write_bytes(data)
    for ext, sha in (PINS | CSHARP).items():
        lang = {"rs": "rust", "cs": "csharp"}.get(ext, ext)
        dest = root / LANGUAGES[lang] / f"Sum-{ext}.ewz"
        subprocess.run([ewiz, "lab", "pack-source", SUM / f"main.{ext}", dest],
                       timeout=60, check=True)
        if digest(dest) != sha:
            raise ValueError(f"Unexpected package for {dest.name}")


def write_sources(folder, lang):
    """Export the exact reviewed sources, plus the standalone project tests."""
    project = ROOT / "tests/apps" / lang
    dest = folder / "project"
    dest.mkdir()
    with ZipFile(folder / f"Suite-{lang}.ewz") as suite, ZipFile(folder / f"Tally-{lang}.ewz") as tally:
        names = set(tally.namelist()) - {"manifest.json"}
        if set(suite.namelist()) != names | {"manifest.json", "morph.frag", "qualification.md"}:
            raise ValueError(f"Different source sets in {lang} packages")
        for name in sorted(names):
            # pack() has verified the full archive before any file is opened here.
            source = project / name
            if not source.resolve().is_relative_to(project.resolve()) or source.is_symlink():
                raise ValueError(f"Invalid source path {name}")
            data = suite.read(name)
            if data != tally.read(name) or source.read_bytes().replace(b"\r\n", b"\n") != data:
                raise ValueError(f"Rebuild the launcher after changing {source}")
            output = dest / name
            output.parent.mkdir(exist_ok=True, parents=True)
            output.write_bytes(data)
        for name in ("morph.frag", "qualification.md", "manifest.json"):
            (dest / name).write_bytes(suite.read(name))
    for name in ("README.md", "LICENSE", "NOTICE", ".gitignore", "tests/cases.json", "tests/verify.py"):
        (dest / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(project / name, dest / name)
    for package in folder.glob("Sum-*.ewz"):
        output = folder / "sum-source"
        output.mkdir()
        ext = package.stem.split("-")[1]
        with ZipFile(package) as archive:
            for name in ("manifest.json", f"main.{ext}"):
                (output / name).write_bytes(archive.read(name))


def planned_projects(root):
    planned = root / "Planned"
    planned.mkdir()
    with (ROOT / "tests/apps/planned.tsv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            key = row["folder"]
            if not re.fullmatch("[a-z][a-z0-9-]*", key) or key in LANGUAGES:
                raise ValueError(f"Unexpected planned language {key}")
            dest = planned / key
            dest.mkdir()
            (dest / "README.md").write_text(
                f"# {row['language']}\n\nPlanned. No EWZ build or results yet.\n\n"
                f"First toolchain to evaluate: {row['first_toolchain_to_evaluate']}.\n\n"
                f"{row['test']}\n\nThen run the shared counter, asset, media and HTTP checks. "
                "Record the runtime and target before claiming native execution.\n", encoding="utf-8")


def write_results(folder, lang, record, attempted):
    data = json.loads((folder / "results/hosted.json").read_bytes())
    lines = [folder.name + " tests", "", f"Open Suite-{lang}.ewz in the development ExeWiz launcher.",
             "Confirm the build, then choose Run all tests.",
             f"Open Tally-{lang}.ewz for the counter demo.",
             "Open project for the Suite sources and standalone tests.",
             "The host window and network fixtures live in src/lab in ExeWiz.", ""]
    if record:
        cases = record["cases"]
        graphics = record["graphics"]
        passed = sum(c["status"] == "pass" for c in cases)
        lines += [f"Local desktop on {record['platform']} ({record['execution']})",
                  f"{passed} of {len(cases)} passed. {len(cases) - passed} outstanding.",
                  f"{graphics['fps']:.1f} frames/s with {graphics['renderer']}",
                  "See test.log for commands and results/local-*.json for the measurements.", ""]
    elif attempted:
        lines += ["Local run failed. See test.log for the last command and error.", ""]
    else:
        lines += ["No local run requested. Use --run to collect a fresh log.", ""]
    heading = ("Hosted results for this Suite package" if data["same_package"] else
               "Earlier hosted baseline only. This build has a different checksum.")
    lines += [heading, data["desktop_run"]]
    for host, row in data["desktop"].items():
        outcome = row.get("unavailable")
        if not outcome:
            outcome = f"{len(row['outcomes']['pass'])} desktop checks passed ({row['execution']})"
        lines.append(f"{host}   {outcome}")
    lines += ["", "Full qualification remains open. See results/hosted.json for both modes."]
    (folder / "Results.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_start(root):
    (root / "START HERE.txt").write_text(
        "Choose a language folder and open its Suite EWZ with the development ExeWiz app.\n"
        "Confirm the build, then choose Run all tests. Start with Rust.\n"
        "If installed, ExeWiz Platform Tests in the Linux application menu opens the Rust suite.\n"
        "The Tally file opens a small counter. Sum files are terminal examples.\n"
        "Results.txt explains the checks. Open project for code. Planned contains proposals only.\n"
        "The apps require local compilers or runtimes. C# may download dependencies.\n"
        "The stable 0.5.1 release cannot run these development samples.\n"
        "See sdk/conformance/README.md in ExeWiz for setup and terminal commands.\n",
        encoding="utf-8")


def exercise(ewiz, folder, lang, profile):
    results = folder / "results"
    suite = folder / f"Suite-{lang}.ewz"
    env = dict(os.environ, EXEWIZ_HOME=str(profile))
    with (folder / "test.log").open("x", encoding="utf-8") as log:
        def run(*args, data=b""):
            print(datetime.now(timezone.utc).isoformat(), "ewiz lab", *args, file=log, flush=True)
            proc = subprocess.run([ewiz, "lab", *args], cwd=folder, env=env, input=data,
                                  capture_output=True, timeout=600)
            for stream in (proc.stdout, proc.stderr):
                if stream:
                    print(stream.decode("utf-8", "replace").rstrip(), file=log)
            print("exit", proc.returncode, file=log, flush=True)
            proc.check_returncode()
            return proc

        try:
            run("check", f"Tally-{lang}.ewz")
            for sample in folder.glob("Sum-*.ewz"):
                proc = run("run-source", sample.name, "--sha256", digest(sample), data=b"2 -5 9\n")
                if proc.stdout != b"6\n" or proc.stderr:
                    raise ValueError("Sum expected 6 and empty stderr")
            for mode in ("headless", "desktop"):
                report = results / f"local-{mode}.json"
                window = mode == "desktop"
                run("suite", suite.name, "--auto" if window else "--headless", "--report",
                    str(report.relative_to(folder)))
                record = validate_report(report, lang, digest(suite), window)
                if window:
                    verify_graphics(record["graphics"], {c["id"]: c["status"] for c in record["cases"]})
            return record
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            print("FAILED", error, file=log)
            return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path, help="Development ewiz executable")
    parser.add_argument("--out", type=Path, default=ROOT / "tests/build", help="New folder only")
    parser.add_argument("--run", action="store_true", help="Compile and run the samples on a desktop")
    args = parser.parse_args()
    ewiz = args.ewiz.resolve(strict=True)
    root = args.out.absolute()
    root.mkdir(parents=True, exist_ok=False)
    history = json.loads(HISTORY.read_bytes())
    failures = []
    with TemporaryDirectory() as temp:
        work = Path(temp)
        for label in LANGUAGES.values():
            (root / label / "results").mkdir(parents=True)
        pack(ewiz, root, work)
        for lang, label in LANGUAGES.items():
            folder = root / label
            files = sorted(folder.glob("*.ewz"))
            (folder / "SHA256SUMS").write_text("".join(f"{digest(p)}  {p.name}\n" for p in files),
                                                encoding="utf-8")
            sha = digest(folder / f"Suite-{lang}.ewz")
            write_json(folder / "results/hosted.json", hosted(history, lang, sha))
            write_sources(folder, lang)
            record = None
            if args.run:
                print("Checking", label, flush=True)
                record = exercise(ewiz, folder, lang, work / lang)
                if record is None:
                    failures.append(label)
            write_results(folder, lang, record, args.run)
    planned_projects(root)
    write_start(root)
    if failures:
        raise SystemExit(f"See test.log in these folders: {', '.join(failures)}")
    print(root)


if __name__ == "__main__":
    main()
