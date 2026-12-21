"""Run the same suite archives on a native runner and verify every reported result."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("output", type=Path, help="New folder for JSON reports")
    parser.add_argument("languages", nargs="*", default=["c", "cpp", "csharp", "go", "rust", "java", "js", "python"])
    parser.add_argument("--window", action="store_true", help="Require a working desktop OpenGL context")
    args = parser.parse_args()
    binary = args.ewiz.resolve(strict=True)
    args.output.mkdir()
    with tempfile.TemporaryDirectory() as work:
        env = dict(os.environ, EXEWIZ_HOME=str(Path(work) / "profile"))
        directory = Path(work) / "samples"
        subprocess.run([binary, "lab", "pack-suite", directory], env=env, timeout=30, check=True)
        reference = Path(__file__).resolve().parents[1] / "sdk/conformance/SUITE-SHA256SUMS"
        expected = {name: sha for sha, name in (line.split() for line in reference.read_text().splitlines())}
        actual = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob("*.ewz")}
        if expected != actual:
            raise SystemExit("Unexpected platform test packages. Check the source, shader and catalog.")
        failures = []
        for lang in args.languages:
            name = f"Suite-{lang}.ewz"
            if name not in actual:
                raise SystemExit("Unknown suite language")
            path = args.output / f"{lang}.json"
            try:
                subprocess.run([binary, "lab", "suite", directory / name,
                                "--auto" if args.window else "--headless", "--report", path],
                               env=env, timeout=600, check=True)
                report = json.loads(path.read_bytes())
                if (report["package_sha256"] != actual[name] or report["language"] != lang
                        or report["qualified"] or len({c["id"] for c in report["cases"]}) != 83):
                    raise ValueError("Invalid report identity or coverage")
                if args.window != bool(report["graphics"]):
                    raise ValueError("Wrong graphics mode")
                network = next((c for c in report["cases"] if c["id"] == "N12"), None)
                if (not network or network["evidence"] != "Language" or network["status"] != "pass"
                        or network["detail"] != f"{lang} read 8 bytes and rejected a 7-byte body"):
                    raise ValueError(f"Missing language HTTP result for {lang}")
                for case in report["cases"]:
                    status = {"Device": "device", "Lab": "planned", "Permission": "permission",
                              "Window": "pass" if args.window else "untested"}.get(case["evidence"], "pass")
                    if case["id"] == "B02" and lang in ("js", "python"):
                        status = "runtime"
                    if case["status"] != status:
                        raise ValueError(f"{case['id']} reported {case['status']} rather than {status}")
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                print(f"{lang} failed: {error}", flush=True)
                failures.append(lang)
        if failures:
            raise SystemExit(f"Failed profiles: {', '.join(failures)}")


if __name__ == "__main__":
    main()
