"""Exercise the same exact lab archives through a local ewiz binary."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ewiz", type=Path)
    parser.add_argument("languages", nargs="*", default=["c", "cpp", "csharp", "go", "rust", "java", "js", "python"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        env = dict(os.environ, EXEWIZ_HOME=str(Path(work) / "profile"))
        binary = args.ewiz.resolve(strict=True)
        samples = Path(work) / "samples"
        subprocess.run([binary, "lab", "pack", samples], env=env, check=True, timeout=30)
        failed = []
        for lang in args.languages:
            try:
                subprocess.run([binary, "lab", "check", samples / f"Tally-{lang}.ewz"],
                               env=env, check=True, timeout=300)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                failed.append(lang)
        if failed:
            raise SystemExit(f"Failed SDK profiles: {', '.join(failed)}")


if __name__ == "__main__":
    main()
