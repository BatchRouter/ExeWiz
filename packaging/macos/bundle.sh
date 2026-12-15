#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
    printf 'Usage: %s <native ExeWiz Rust binary> <output parent directory>\n' "$0" >&2
    exit 2
fi
launcher=$1
output=$2
[[ -f "$launcher" && -x "$launcher" ]] || { printf 'Build the ExeWiz GUI for this macOS architecture first.\n' >&2; exit 1; }
script_dir=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$output"
output=$(cd "$output" && pwd)
bundle="$output/ExeWiz.app"
[[ ! -e "$bundle" && ! -L "$bundle" ]] || { printf 'An ExeWiz bundle already exists in %s\n' "$output" >&2; exit 1; }

staging=$(mktemp -d "$output/.exewiz-stage.XXXXXXXX")
trap 'rmdir "$staging" 2>/dev/null || true' EXIT
stage="$staging/ExeWiz.app"
mkdir -p "$stage/Contents/MacOS" "$stage/Contents/Resources"
install -m 644 "$script_dir/Info.plist" "$stage/Contents/Info.plist"
install -m 644 "$script_dir/ExeWiz.icns" "$stage/Contents/Resources/ExeWiz.icns"
install -m 755 "$launcher" "$stage/Contents/MacOS/ExeWiz-ui"

# Match a thin or universal Rust binary with the same supported Swift architectures.
architectures=$(lipo -archs "$launcher")
for architecture in $architectures; do
    case "$architecture" in
        x86_64|arm64) ;;
        *) printf 'Unsupported macOS architecture %s\n' "$architecture" >&2; exit 1 ;;
    esac
    SDK=$(xcrun --sdk macosx --show-sdk-path)
    xcrun swiftc -O -sdk "$SDK" -target "$architecture-apple-macos13.0" \
        "$script_dir/Launcher.swift" -o "$staging/ExeWiz-$architecture"
done
args=()
for architecture in $architectures; do
    args+=("$staging/ExeWiz-$architecture")
done
lipo -create "${args[@]}" -output "$stage/Contents/MacOS/ExeWiz"
for binary in "${args[@]}"; do rm -f "$binary"; done

identity=${EXEWIZ_MAC_SIGNING_IDENTITY:--}
if [[ "$identity" == "-" ]]; then
    codesign --force --sign - --timestamp=none "$stage/Contents/MacOS/ExeWiz-ui"
    codesign --force --sign - --timestamp=none "$stage"
else
    codesign --force --sign "$identity" --timestamp --options runtime "$stage/Contents/MacOS/ExeWiz-ui"
    codesign --force --sign "$identity" --timestamp --options runtime "$stage"
fi
codesign --verify --deep --strict "$stage"
mv "$stage" "$bundle"
printf '%s\n' "$bundle"
