"""Test the installed handler in a disposable profile on each native runner."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

APP = "org.exewiz.menu-fixture"
NAME = "Menu Fixture"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def powershell(command):
    return subprocess.check_output(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-STA",
            "-Command",
            "$ErrorActionPreference = 'Stop'; " + command,
        ],
        encoding="utf-8",
        timeout=30,
    ).strip()


def shortcut():
    if sys.platform == "win32":
        programs = powershell("[Environment]::GetFolderPath('Programs')")
        require(programs, "Missing Programs folder")
        return Path(programs) / "ExeWiz" / f"{NAME}.lnk"
    if sys.platform == "darwin":
        return Path.home() / "Applications" / "ExeWiz Apps" / f"{NAME}.ewiz"
    return (
        Path(os.environ["XDG_DATA_HOME"])
        / "applications"
        / f"com.batchrouter.ExeWiz.app.{APP}.desktop"
    )


def check_target(link, cli, managed):
    if sys.platform == "win32":
        os.environ["EWIZ_MENU_LINK"] = str(link)
        info = json.loads(
            powershell(
                "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:EWIZ_MENU_LINK); "
                "[PSCustomObject]@{target=$s.TargetPath;args=$s.Arguments} | ConvertTo-Json -Compress"
            )
        )
        require(
            cli.with_name("ExeWiz.exe").samefile(info["target"]),
            "Wrong Start menu launcher",
        )
        expected = str(managed).removeprefix("\\\\?\\")
        require(
            info["args"] == f'"{expected}"', f"Wrong shortcut argument {info['args']}"
        )
    elif sys.platform == "darwin":
        require(link.is_symlink() and link.samefile(managed), "Wrong Applications link")
    else:
        subprocess.run(["desktop-file-validate", link], check=True, timeout=10)
        require(
            f'Exec="/usr/lib/exewiz/ExeWiz" "{managed}"'
            in link.read_text().splitlines(),
            "Wrong system desktop command",
        )


def exercise(cli, root):
    def ewiz(*args, publisher=None, reject=None):
        env = os.environ.copy()
        if publisher:
            env["EXEWIZ_HOME"] = str(root / publisher)
        result = subprocess.run(
            [cli, *args],
            cwd=root,
            check=False,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        if reject:
            require(
                result.returncode != 0 and reject in result.stderr,
                f"Expected refusal ({reject}) for {args}, got {result}",
            )
        else:
            require(result.returncode == 0, f"{args} failed: {result.stderr}")
        return result.stdout

    def entries():
        return [app for app in json.loads(ewiz("list")) if app["info"]["id"] == APP]

    def build(version, dest, publisher="publisher"):
        ewiz(
            "quick",
            "game",
            "--name",
            NAME,
            "--id",
            APP,
            "--install",
            "--version",
            version,
            "--update",
            latest,
            "-o",
            dest,
            publisher=publisher,
        )
        return dest.read_bytes()

    def verify(expected, updates):
        (app,) = entries()
        require(
            app["approved"] and app["installed"] and app["updates"] == updates,
            "Unexpected launch or update permission",
        )
        managed = Path(app["path"])
        require(
            managed.read_bytes() == expected and not managed.samefile(first),
            "Wrong package",
        )
        require(link.is_file(), f"Shortcut missing at {link}")
        check_target(link, cli, managed)
        return managed

    def remove(managed):
        ewiz("remove", "--yes", APP)
        require(
            not entries()
            and not os.path.lexists(link)
            and not os.path.lexists(managed),
            "Removal left a package or shortcut",
        )
        require(first.read_bytes() == original, "Original package changed")

    link = shortcut()
    require(not entries() and not os.path.lexists(link), "Fixture already exists")
    (root / "game").mkdir()
    (root / "game/index.html").write_text(
        "<!doctype html><title>Menu fixture</title>Ready"
    )
    first = root / f"{NAME}.ewz"
    latest = root / "latest.ewz"
    original = build("1.0.0", first)
    ewiz("install", first, reject="Cancelled")
    require(
        not entries() and not os.path.lexists(link),
        "Unexpected unattended installation",
    )
    for _ in range(2):
        ewiz("install", "--yes", first)
        verify(original, False)
    ewiz("updates", APP, "on")
    build("2.0.0", latest, "other")
    ewiz("update", APP, reject="signing key")
    verify(original, True)
    latest.write_bytes(b"interrupted update")
    ewiz("update", APP, reject="verification")
    verify(original, True)
    latest.unlink()
    upgraded = build("1.1.0", latest)
    ewiz("update", APP)
    managed = verify(upgraded, True)
    ewiz("install", "--yes", first, reject="older")
    require(verify(upgraded, True) == managed, "Managed path changed")
    remove(managed)
    ewiz("install", "--yes", first)
    remove(verify(original, False))
    print(
        "Installed shortcut, cancellation, reinstall, update, refusals and cleanup passed"
    )


if __name__ == "__main__":
    executable = Path(sys.argv[1]).resolve(strict=True)
    os.environ.pop("EXEWIZ_HOME", None)
    with tempfile.TemporaryDirectory(prefix="menu test ") as directory:
        root = Path(directory)
        if sys.platform == "linux":
            os.environ.update(
                HOME=str(root),
                XDG_DATA_HOME=str(root / "data"),
                XDG_CACHE_HOME=str(root / "cache"),
                XDG_CONFIG_HOME=str(root / "config"),
            )
        else:
            require(
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted",
                "Windows and macOS need a disposable GitHub-hosted desktop profile",
            )
        exercise(executable, root)
