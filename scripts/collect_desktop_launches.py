"""Extract only verified launch pairs from one CoreWiz desktop job log."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parents[1]
MATRIX = BASE / "research/results/installer-matrix.tsv"


def expected(target):
    with MATRIX.open(encoding="utf-8") as file:
        return {row["repository"]: (row["release"][1:], row["sha256"])
                for row in csv.DictReader(file, delimiter="\t")
                if target in row["extracted_targets"].split(",")
                and (row["package_kind"] == "current-native" or
                     (row["repository"], row["release"]) == ("StartWiz", "v0.2.14"))}


def removal_steps(name):
    if name in {"FileWiz", "ShellWiz", "KeyWiz", "StartWiz"}:
        return "install, remove"
    return "install, CLI help, remove"


def windows_inputs(target):
    with MATRIX.with_name("windows-first.tsv").open(encoding="utf-8") as file:
        return {r["product"]: (r["executable"], r["executable_sha256"])
                for r in csv.DictReader(file, delimiter="\t") if r["target"] == target}


def collect(lines, target, *, mesa=False):
    prefix = "MESA_" if mesa else ""
    if mesa:
        inputs = windows_inputs(target)
        if not inputs:
            raise ValueError("A Windows target is required")
        # These are data from the pinned CoreWiz snapshot, never executed.
        source = (BASE / "research/suite/software_graphics.py").read_text(encoding="utf-8")
        match = re.search(rf'"{re.escape(target)}": "([a-f0-9]{{64}})"', source)
        if not match:
            raise ValueError("Missing renderer checksum")
        renderer = match[1]
    pins = expected(target)
    if not pins:
        raise ValueError(f"No native candidates for {target}")
    records = {}
    pending = None
    base_passes = set()
    for raw in lines:
        line = re.sub(r"^\d{4}-\d\d-\d\dT[0-9:.]+Z ", "", raw.strip())
        if line.startswith("FAIL "):
            raise ValueError("This job reported a failure and cannot certify a complete host")
        if mesa and line.startswith("PASS "):
            parts = line.split()
            # check_history runs after this matrix and also prints PASS lines.
            if len(parts) < 4 or parts[2] not in pins or parts[3] != pins[parts[2]][0]:
                continue
            if parts[2] in base_passes:
                raise ValueError("Duplicate original installer result")
            app = parts[2]
            steps = removal_steps(app)
            if line != f"PASS {target} {app} {pins[app][0]} {steps}":
                raise ValueError("Original installer did not pass")
            base_passes.add(app)
        if line.startswith(prefix + "WINDOW "):
            if pending is not None:
                raise ValueError("Missing removal result")
            row = json.loads(line.removeprefix(prefix + "WINDOW "))
            name = row["product"]
            if (name in records or row["target"] != target
                    or pins.get(name) != (row["version"], row["base_sha256" if mesa else "sha256"])):
                raise ValueError("Wrong installer identity or duplicate observation")
            pair = row["observations"]
            if [item["launch"] for item in pair] != ["first", "repeat"]:
                raise ValueError("Missing first or repeat launch")
            binary = pair[0]["executable"]
            if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._-]{0,100}", binary):
                raise ValueError("Expected an executable basename")
            extra = []
            if mesa:
                if (name not in base_passes or row["renderer_sha256"] != renderer
                        or inputs.get(name) != (binary, row["executable_sha256"])
                        or not re.fullmatch(r"[a-f0-9]{64}", row["sha256"])
                        or row["sha256"] == row["base_sha256"]):
                    raise ValueError("Unverified test variant")
                extra = [row["sha256"], row["executable_sha256"], renderer]
            sizes = []
            for item in pair:
                if item["executable"] != binary:
                    raise ValueError("Executable changed on relaunch")
                for key, minimum in (("width", 200), ("height", 240 if target.startswith("windows-") else 120)):
                    if type(item[key]) is not int or item[key] < minimum:
                        raise ValueError("Wrong window dimensions")
                    sizes.append(item[key])
            pending = name
        elif pending and line.startswith(prefix + "PASS "):
            version, digest = pins[pending]
            steps = "install, remove" if mesa else removal_steps(pending)
            if line != f"{prefix}PASS {target} {pending} {version} {steps}":
                raise ValueError(f"Wrong removal result for {pending}")
            records[pending] = [target, pending, version, digest, binary, *sizes, "yes", *extra]
            pending = None
    if pins.keys() != records.keys():
        raise ValueError(f"Missing desktop results for {sorted(pins.keys() - records.keys())}")
    return [records[name] for name in sorted(records)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("log", type=Path)
    parser.add_argument("--mesa", action="store_true", help="Require a separate pinned renderer package")
    args = parser.parse_args()
    with args.log.open(encoding="utf-8-sig") as file:
        rows = collect(file, args.target, mesa=args.mesa)
    output = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    extra = ["variant_sha256", "executable_sha256", "renderer_sha256"] if args.mesa else []
    output.writerow(["target", "product", "version", "sha256", "executable",
                     "first_width", "first_height", "repeat_width", "repeat_height", "removed", *extra])
    output.writerows(rows)
