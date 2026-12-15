#!/usr/bin/env bash
# Build the launcher for this Linux or Mac host and bundle the four examples.
set -euo pipefail

cd "$(dirname "$0")/.."
root=$PWD
case "$(uname -s)" in
    Darwin) platform=macos ;;
    Linux) platform=linux ;;
    *) echo "Use a native Linux or macOS shell to build this preview." >&2; exit 1 ;;
esac
case "$(uname -m)" in
    arm64|aarch64) arch=arm64 ;;
    x86_64) arch=x64 ;;
    *) echo "This CPU is unsupported." >&2; exit 1 ;;
esac
target=${CARGO_TARGET_DIR:-"$root/target"}
cargo build --locked --release --target-dir "$target"
cargo test --locked --release --target-dir "$target"
bin="$target/release"
version=$("$bin/ewiz" --version | awk '{print $NF}')
output=${EXEWIZ_PREVIEW_DIR:-"$root/dist"}
mkdir -p "$output"
dest="$output/ExeWiz-$version-$platform-$arch.tar.gz"
if [[ -e "$dest" || -L "$dest" ]]; then
    echo "Move the existing archive before rebuilding $dest" >&2
    exit 1
fi
stage=$(mktemp -d "${TMPDIR:-/tmp}/exewiz.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
install -m 755 "$bin/ewiz" "$stage/ewiz"
if [[ "$platform" == macos ]]; then
    bash packaging/macos/bundle.sh "$bin/ExeWiz" "$stage"
    gui=ExeWiz.app
else
    install -m 755 "$bin/ExeWiz" "$stage/ExeWiz"
    gui=ExeWiz
fi

"$stage/ewiz" pack examples/orbit.json -o "$stage/Orbit.ewz" --test
"$stage/ewiz" quick examples/Orbit --name Orbit --id org.exewiz.orbit --install -o "$stage/Orbit-Setup.ewz" --test
"$stage/ewiz" build examples/portable/Counter --name "Visit Counter" --id org.exewiz.counter -o "$stage/VisitCounter.ewz" --test
"$stage/ewiz" build examples/portable/Greeting/main.wat --name "Hello WASI" --id org.exewiz.greeting -o "$stage/HelloWasi.ewz" --test
files=("$gui" ewiz Orbit.ewz Orbit-Setup.ewz VisitCounter.ewz HelloWasi.ewz)
if [[ "${EXEWIZ_BUILD_MANUAL:-0}" == 1 ]]; then
    python3 scripts/build_manual.py --output "$stage/ExeWiz-Manual.html"
    files+=(ExeWiz-Manual.html)
fi
tar -czf "$stage/kit.tar.gz" -C "$stage" "${files[@]}" \
    -C "$root" README.md TERMINAL.md ARCHITECTURE.md packaging/README.md packaging/macos/smoke.sh \
    docs/packaging.md docs/updates.md docs/macos-testing.md docs/troubleshooting.md \
    docs/compression.md docs/dotnet.md site/assets/exewiz.svg \
    LICENSE NOTICE notices/README.md notices/dependency-versions.txt \
    notices/dependency-licenses.txt notices/upstream-license-addenda.txt \
    notices/ZipWiz/LICENSE notices/ZipWiz/NOTICE \
    examples/Orbit/index.html examples/orbit.json examples/zipwiz.json \
    examples/dotnet/HelloWiz/HelloWiz.csproj examples/dotnet/HelloWiz/Program.cs \
    examples/dotnet/Info.plist examples/dotnet/recipe.json \
    docs/build.md docs/doctor.md docs/portable.md \
    docs/sdk.md docs/storage.md docs/engines.md \
    docs/distributed.md examples/portable/Counter/main.lua examples/portable/Greeting/main.wat \
    sdk/c/exewiz_sdk.h sdk/cpp/exewiz_sdk.hpp sdk/csharp/ExeWizSdk.cs \
    sdk/go/exewizsdk.go sdk/java/ExeWizSdk.java sdk/js/exewiz-sdk.mjs \
    sdk/lua/main.lua sdk/python/exewiz_sdk.py sdk/rust/exewiz_sdk.rs \
    integrations/stage_export.py integrations/github/actionlint.yaml integrations/github/universal.yml \
    integrations/godot/addons/exewiz/plugin.cfg integrations/godot/addons/exewiz/plugin.gd integrations/unity/Assets/Editor/ExeWizExport.cs
tar -tzf "$stage/kit.tar.gz" >/dev/null
mv "$stage/kit.tar.gz" "$dest"
printf 'Created %s\n' "$dest"
