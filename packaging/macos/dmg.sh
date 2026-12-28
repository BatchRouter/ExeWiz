#!/usr/bin/env bash
# Build the ExeWiz drag-to-Applications disk image from already built release binaries.
# Usage: dmg.sh <version> <x64|arm64> <dir with ExeWiz and ewiz> <output dir>
set -euo pipefail
[[ $# -eq 4 ]] || { echo "Usage: $0 <version> <x64|arm64> <binary dir> <output dir>" >&2; exit 2; }
version=$1 arch=$2 bin=$3 out=$4
script_dir=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"; out=$(cd "$out" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/image"
bash "$script_dir/bundle.sh" "$bin/ExeWiz" "$work/image" >/dev/null
app="$work/image/ExeWiz.app"
# Ship the CLI inside the bundle; bundle.sh signed the app, so re-sign after adding it.
install -m 755 "$bin/ewiz" "$app/Contents/MacOS/ewiz"
identity=${EXEWIZ_MAC_SIGNING_IDENTITY:--}
codesign --force --sign "$identity" --timestamp=none "$app/Contents/MacOS/ewiz"
codesign --force --sign "$identity" --timestamp=none "$app"
codesign --verify --deep --strict "$app"
ln -s /Applications "$work/image/Applications"
cat > "$work/image/Command line.txt" <<'TXT'
To use the ewiz command in Terminal after copying ExeWiz to Applications:

  sudo ln -sf /Applications/ExeWiz.app/Contents/MacOS/ewiz /usr/local/bin/ewiz
TXT
dmg="$out/ExeWiz-$version-macos-$arch.dmg"
hdiutil create -volname "ExeWiz $version" -srcfolder "$work/image" -fs HFS+ -format UDZO -ov "$dmg" >/dev/null
hdiutil verify "$dmg" >/dev/null
printf '%s\n' "$dmg"
