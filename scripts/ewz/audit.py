"""Read public Wiz release metadata and write the EWZ release ledger."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def projects():
    # CoreWiz keeps the one list of Wiz repositories.
    catalog = json.loads(subprocess.check_output([
        "gh", "api", "-H", "Accept: application/vnd.github.raw+json",
        "repos/BatchRouter/CoreWiz/contents/repositories.json",
    ]))
    return sorted([catalog["workspace"]] + [
        p["repository"] for p in catalog["projects"] + catalog["previewProjects"]
    ])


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
        "Refresh from ExeWiz with `python3 scripts/ewz/audit.py`. See the "
        "[product audit](https://github.com/BatchRouter/CoreWiz/blob/dev/docs/wiz-audit.md) for the scope of runtime checks.",
        "", "| Release | Channel | Immutable | EWZ assets |", "| --- | --- | --- | --- |", *rows, "",
    ])


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    (ROOT / "docs/ewz-coverage.md").write_text(ledger(), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
