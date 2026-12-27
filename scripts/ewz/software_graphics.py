"""Build disposable Windows test packages with Mesa for GPU-less CI workers."""
import hashlib
import json
import shutil
import subprocess
import zipfile

from package_apps import relative

# Extracted from the pinned 26.3.2 llvmpipe archives used by the ExeWiz lab.
RENDERERS = {
    "windows-arm64": "fdb38fcf926c19fa02d0b6fb6280d554243bfea772deef0534dffe423afaa6f1",
    "windows-x64": "12acadff9aff7fabd6244503c5ab5a4e51bf8cb96e0eb1336151d2f0cb2cb779",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage(package, expected, target, renderer, root):
    """Copy the exact native target from a reviewed input into a new test project."""
    if digest(package) != expected or digest(renderer) != RENDERERS[target]:
        raise ValueError("Unrecognized app or software renderer")
    root.mkdir()
    with zipfile.ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        build, = (b for b in manifest["builds"] if b["target"] == target)
        entry = relative(build["entry"])
        if len(entry.parts) != 1 or entry.suffix.lower() != ".exe":
            raise ValueError("Expected the Windows desktop executable at the package root")
        for record in build["files"]:
            path = relative(record["path"])
            destination = root / path
            destination.parent.mkdir(exist_ok=True, parents=True)
            if record.get("storage") == "shared":
                mode = "exec" if record["executable"] else "data"
                member = f"shared/{mode}/{record['sha256']}"
            else:
                member = f"payload/{target}/{path.as_posix()}"
            if record.get("codec") or archive.getinfo(member).file_size != record["size"]:
                raise ValueError("Expected a plain ZIP member of the declared size")
            with archive.open(member) as src, destination.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if digest(destination) != record["sha256"]:
                raise ValueError(f"Incorrect bytes for {path.name}")
    if not (root / entry).is_file():
        raise ValueError("Missing desktop entry")
    with renderer.open("rb") as src, (root / "opengl32.dll").open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if digest(root / "opengl32.dll") != RENDERERS[target]:
        raise ValueError("Incorrect renderer copy")
    return {"id": manifest["id"], "name": manifest["name"], "version": manifest["version"],
            "mode": "install", "sources": [{"target": target, "root": root.name, "entry": entry.name}]}


def pack(ewiz, package, expected, target, renderer, work):
    root = work / "graphics"
    recipe = stage(package, expected, target, renderer, root)
    path = work / "test.json"
    path.write_text(json.dumps(recipe), encoding="utf-8")
    result = work / "test-only.ewz"
    subprocess.run([ewiz, "pack", path, "--platform-specific", "--test", "-o", result],
                   cwd=work, check=True, timeout=300, stdout=subprocess.DEVNULL)
    return result, digest(root / recipe["sources"][0]["entry"])
