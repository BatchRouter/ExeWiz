#!/usr/bin/env bash
# Build the launcher and terminal tool for this Linux or Mac host into a minimal kit.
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

# The kit carries only the two programs, the README and the licences they need.
# Examples, guides and SDKs stay in the repository; the manual is a separate download.
if [[ "${EXEWIZ_BUILD_MANUAL:-0}" == 1 ]]; then
    python3 scripts/build_manual.py --output "$output/ExeWiz-Manual.html"
fi
tar -czf "$stage/kit.tar.gz" -C "$stage" "$gui" ewiz \
    -C "$root" README.md \
    LICENSE NOTICE notices/README.md notices/dependency-versions.txt \
    notices/dependency-licenses.txt notices/upstream-license-addenda.txt \
    notices/ZipWiz/LICENSE notices/ZipWiz/NOTICE
tar -tzf "$stage/kit.tar.gz" >/dev/null
mv "$stage/kit.tar.gz" "$dest"
printf 'Created %s\n' "$dest"
