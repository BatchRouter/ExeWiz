"""Check suite READMEs and optionally write the public release inventory."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess

CORE = Path(__file__).resolve().parents[2]
SECTIONS = [
    "Install", "Quick start", "Features", "Research and benchmarks",
    "Build from source", "The Wiz family", "License",
]


def projects():
    catalog = json.loads((CORE / "repositories.json").read_bytes())
    return sorted([catalog["workspace"]] + [
        p["repository"] for p in catalog["projects"] + catalog["previewProjects"]
    ])


def check_readmes(repos):
    errors = []
    for repo in projects():
        name = repo.split("/")[1]
        readme = (CORE if name == "CoreWiz" else repos / name) / "README.md"
        if not readme.is_file():
            errors.append(f"{name} missing {readme}")
            continue
        text = readme.read_text(encoding="utf-8")
        headings = re.findall(r"^## (.+)$", text, re.M)
        if headings != SECTIONS:
            errors.append(f"{name} unexpected sections {headings}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"{len(projects())} READMEs share the same seven sections")


def published(repo):
    pages = subprocess.check_output([
        "gh", "api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100",
    ])
    for page in json.loads(pages):
        for release in page:
            if not release["draft"]:
                yield release


def ledger():
    rows = []
    missing = frozen = previews = 0
    for repo in projects():
        name = repo.split("/")[1]
        for release in published(repo):
            tag = release["tag_name"]
            assets = sorted(a["name"] for a in release["assets"] if a["state"] == "uploaded"
                            and a["name"].lower().endswith((".ewz", ".ewiz")))
            immutable = release["immutable"]
            preview = release["prerelease"]
            missing += not assets
            frozen += bool(immutable and not assets)
            previews += preview
            kind = "Preview" if preview else "Stable"
            lock = "Yes" if immutable else "No"
            files = ", ".join(f"`{asset}`" for asset in assets) or "Missing"
            rows.append(f"| [{name} {tag}]({release['html_url']}) | {kind} | {lock} | {files} |")
    date = datetime.now(timezone.utc).date()
    return "\n".join([
        "# Published EWZ coverage", "",
        f"GitHub Releases snapshot from {date} UTC. {len(rows)} public releases, "
        f"including {previews} previews. {missing} have no attached EWZ file. "
        f"GitHub marks {frozen} of those {missing} as immutable.", "",
        "An asset name establishes presence only. Check the manifest, supported targets, "
        "digest and installation before advertising it. Archived examples inside a kit "
        "and links to a separate installer do not count as release attachments.", "",
        "Refresh from CoreWiz with `python3 scripts/ewz/audit.py --repos .. --refresh` "
        "for sibling checkouts. See the [product audit](wiz-audit.md) for the scope of runtime checks.",
        "", "| Release | Channel | Immutable | EWZ assets |", "| --- | --- | --- | --- |", *rows, "",
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", type=Path, default=CORE / "projects")
    parser.add_argument("--refresh", action="store_true", help="Query GitHub CLI and replace the release ledger")
    args = parser.parse_args()
    check_readmes(args.repos)
    if args.refresh:
        (CORE / "docs/ewz-coverage.md").write_text(ledger(), encoding="utf-8")


if __name__ == "__main__":
    main()
