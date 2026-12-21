"""Combine six verified kits and their host installers without merging artifacts by filename."""
import hashlib
from pathlib import Path
import shutil
import tomllib

MANUAL = "ExeWiz-Manual.html"
INSTALLERS = {"linux": (".deb", ".rpm"), "macos": (".dmg",), "windows": ("-setup.exe",)}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_files(folder, expected):
    if folder.is_symlink() or set(folder.iterdir()) != {folder / name for name in expected}:
        raise ValueError(f"Unexpected file set in {folder.name}")
    for path in folder.iterdir():
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Expected a nonempty file: {path.name}")


def stage(root, incoming, output):
    version = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
    files = {name: root / name for name in ("install.sh", "install.ps1")}
    manual_digest = None
    for system, suffixes in INSTALLERS.items():
        for arch in ("x64", "arm64"):
            target = f"{system}-{arch}"
            stem = f"ExeWiz-{version}-{target}"
            kit = incoming / f"ExeWiz-{target}"
            archive = stem + (".zip" if system == "windows" else ".tar.gz")
            require_files(kit, {archive, MANUAL, "SHA256SUMS"})
            expected = f"{digest(kit / archive)}  {archive}\n"
            if (kit / "SHA256SUMS").read_text(encoding="ascii") != expected:
                raise ValueError(f"Wrong kit digest for {target}")
            manual = digest(kit / MANUAL)
            if manual_digest is not None and manual != manual_digest:
                raise ValueError(f"Manual differs for {target}")
            manual_digest = manual
            files[MANUAL] = kit / MANUAL
            files[archive] = kit / archive
            installers = incoming / f"installer-{target}"
            names = {stem + suffix for suffix in suffixes}
            require_files(installers, names)
            files.update({name: installers / name for name in names})
    output.mkdir()
    for name, path in files.items():
        shutil.copyfile(path, output / name)
    require_files(output, files)
    sums = "".join(f"{digest(output / name)}  {name}\n" for name in sorted(files))
    (output / "SHA256SUMS").write_bytes(sums.encode("ascii"))


if __name__ == "__main__":
    stage(Path.cwd(), Path("incoming"), Path("dist"))
