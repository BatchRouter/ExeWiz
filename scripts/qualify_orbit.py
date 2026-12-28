"""Generate the Orbit checklist and audit direct versus packaged evidence.

The audit is a completeness check. It cannot grant release approval.
Run with --template to see the JSON format for one environment.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "research/reports"
CATALOG = REPORTS / "EWZ platform qualification.md"
CHECKLIST = REPORTS / "Orbit case checklist.md"
TARGETS = ("linux-x64", "linux-arm64", "windows-x64", "windows-arm64",
           "macos-x64", "macos-arm64", "android-arm64", "ios-arm64")
VERSIONS = ("minimum", "current")
IDS = [f"{letter}{i:02}" for letter, count in zip("BLSPNGAUR", (11, 9, 10, 9, 12, 10, 5, 7, 10))
       for i in range(1, count + 1)]
META = ("os_version", "machine", "compiler", "driver", "binary", "reviewer")
CANDIDATE = ("revision", "runner_revision", "fixtures_sha256", "policy_sha256")


def catalog():
    rows = {}
    for line in CATALOG.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\| [A-Z]\d\d \|", line):
            case, group, title, owner, requirement = (s.strip() for s in line.strip("|").split("|"))
            if case in rows:
                raise ValueError(f"Duplicate catalog row {case}")
            rows[case] = (group, title, owner, requirement)
    if list(rows) != IDS:
        raise ValueError("Catalog changed. Review the qualification contract before proceeding.")
    return rows


def checklist():
    lines = ["# Orbit Lab · 83 required checks", "",
             "Use this checklist for each OS, CPU and version in the [C++ goal](Orbit%20C++%20qualification.md). "
             "Keep separate direct and packaged evidence. The owner in parentheses comes from the "
             "[original catalog](EWZ%20platform%20qualification.md). Identify the actual implementation "
             "in each result. A host test cannot stand in for a language test.", "",
             "This is a blank template. Use the evidence audit for current coverage. "
             "Regenerate it from the catalog with `python3 scripts/qualify_orbit.py --write-checklist`."]
    previous = None
    for case, (group, title, owner, requirement) in catalog().items():
        if group != previous:
            lines += ["", f"## {group}", ""]
            previous = group
        lines.append(f"- [ ] **{case} · {title}** ({owner})\n  {requirement}")
    return "\n".join(lines) + "\n"


def template(target, version):
    return {"target": target, "version": version, "package_sha256": pinned(),
            "catalog_sha256": sha256(CATALOG.read_text(encoding="utf-8").encode()).hexdigest(),
            "native": False, "physical": False,
            **dict.fromkeys(META + CANDIDATE, ""),
            "cases": {case: {"status": "pending", "owner": "", "expected": "",
                             "observed": "", "direct": "", "packaged": "", "comparison": ""}
                      for case in catalog()}}


def pinned():
    digest, filename = (ROOT / "tests/orbit.sha256").read_text().split()
    if not re.fullmatch("[a-f0-9]{64}", digest) or filename != "Orbit-cpp.ewz":
        raise ValueError("Invalid source package pin")
    return digest


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate key {key}")
        result[key] = value
    return result


def present(item):
    return isinstance(item, str) and item.strip() and item.strip().lower() not in {
        "pending", "unknown", "n/a", "todo", "untested", "skip", "blocked"}


def valid_case(folder, case, row):
    if not isinstance(row, dict) or row.get("status") != "pass":
        return False
    if not all(present(row.get(k)) for k in ("owner", "expected", "observed")):
        return False
    for side in ("direct", "packaged", "comparison"):
        path = folder / case / (side + ".json")
        if (path.parent.is_symlink() or path.is_symlink() or not path.is_file()
                or not 1 <= path.stat().st_size <= 4 * 1024 * 1024):
            return False
        data = path.read_bytes()
        if sha256(data).hexdigest() != row.get(side):
            return False
        detail = json.loads(data, object_pairs_hook=unique)
        if (not isinstance(detail, dict) or detail.get("case") != case or detail.get("mode") != side
                or detail.get("status") != "pass" or not present(detail.get("observation"))):
            return False
    return True


def inspect(folder, target, version, candidate):
    path = folder / "run.json"
    if not path.is_file():
        return [], "missing run.json"
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if not isinstance(data, dict):
        return [], "invalid run"
    expected = template(target, version)
    for k in ("target", "version", "package_sha256", "catalog_sha256"):
        if data.get(k) != expected[k]:
            return [], f"wrong {k}"
    if data.get("native") is not True or data.get("physical") is not True:
        return [], "native physical-device evidence required for final sign-off"
    if not all(present(data.get(k)) for k in META + CANDIDATE):
        return [], "missing environment or candidate fields"
    for k in CANDIDATE:
        if not re.fullmatch("[0-9a-f]{64}" if k.endswith("sha256") else "[0-9a-f]{40,64}", data[k]):
            return [], f"invalid {k}"
    identity = tuple(data[k] for k in CANDIDATE)
    if candidate.setdefault("identity", identity) != identity:
        return [], "mixed release candidates"
    cases = data.get("cases")
    if not isinstance(cases, dict) or set(cases) != set(IDS):
        return [], "missing or unexpected case IDs"
    passed = [case for case in IDS if valid_case(folder, case, cases[case])]
    return passed, "" if len(passed) == len(IDS) else "open " + " ".join(c for c in IDS if c not in passed)


def audit(directory):
    total = 0
    candidate = {}
    for target in TARGETS:
        for version in VERSIONS:
            folder = directory / target / version
            try:
                if any(p.is_symlink() for p in (folder, folder.parent, folder / "run.json")):
                    raise ValueError("linked evidence directory or report")
                passed, reason = inspect(folder, target, version, candidate)
            except (OSError, ValueError, RecursionError) as err:
                passed, reason = [], str(err)
            total += len(passed)
            print(f"{target:16} {version:8} {len(passed):2}/{len(IDS)}  {reason}".rstrip())
    required = len(IDS) * len(TARGETS) * len(VERSIONS)
    print(f"{total}/{required} evidence records complete. " +
          ("Manual release review required." if total == required else "Qualification incomplete."))
    return 0 if total == required else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--checklist", action="store_true", help="Verify the checked-in checklist")
    group.add_argument("--write-checklist", action="store_true")
    group.add_argument("--template", choices=TARGETS)
    parser.add_argument("--version", choices=VERSIONS, default="current")
    args = parser.parse_args()
    if args.write_checklist:
        CHECKLIST.write_text(checklist(), encoding="utf-8")
        return 0
    if args.template:
        print(json.dumps(template(args.template, args.version), indent=2))
        return 0
    if CHECKLIST.read_text(encoding="utf-8") != checklist():
        parser.error("Checklist and catalog differ")
    if args.checklist:
        print(f"All {len(IDS)} checklist entries match the research catalog.")
        return 0
    if args.directory is None:
        parser.error("Supply an evidence directory")
    return audit(args.directory)


if __name__ == "__main__":
    sys.exit(main())
