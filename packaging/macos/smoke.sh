#!/usr/bin/env bash
# Verify a trusted preview archive on a native macOS host without opening GUI apps.
set -euo pipefail

fail() {
    printf 'macOS smoke test failed: %s\n' "$*" >&2
    exit 1
}

if [[ $# -lt 1 || $# -gt 2 ]]; then
    printf 'Usage: bash %s <trusted macOS preview .tar.gz> [arm64|x86_64]\n' "$0" >&2
    exit 2
fi

[[ "$(uname -s)" == Darwin ]] || fail "Run this check on macOS."
host_arch=$(uname -m)
expected_arch=${2:-"$host_arch"}
case "$expected_arch" in
    arm64|x86_64) ;;
    *) fail "Expected processor must be arm64 or x86_64." ;;
esac
[[ "$host_arch" == "$expected_arch" ]] || fail "Host reports $host_arch, expected $expected_arch."
translated=$(/usr/sbin/sysctl -n sysctl.proc_translated 2>/dev/null || true)
[[ "$translated" != 1 ]] || fail "Start a native terminal instead of Rosetta."
archive=$(cd "$(dirname "$1")" && pwd -P)/$(basename "$1")
[[ -f "$archive" && -r "$archive" ]] || fail "Cannot read archive $archive."
# The kit ships no sample packages, so build them from this checkout's examples.
repo=$(cd "$(dirname "$0")/../.." && pwd -P)
printf 'Host macOS %s, %s\n' "$(sw_vers -productVersion)" "$host_arch"

stage=$(mktemp -d "${TMPDIR:-/tmp}/exewiz-smoke.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
stage=$(cd "$stage" && pwd -P)
kit="$stage/kit files"
mkdir "$kit" "$stage/scratch"
export TMPDIR="$stage/scratch"
export EXEWIZ_HOME="$stage/isolated profile"
export LC_ALL=C
tar -xzf "$archive" -C "$kit"

app="$kit/ExeWiz.app"
cli="$kit/ewiz"
bridge="$app/Contents/MacOS/ExeWiz"
gui="$app/Contents/MacOS/ExeWiz-ui"
plist="$app/Contents/Info.plist"
samples="$stage/samples"
orbit="$samples/Orbit.ewz"
installer="$samples/Orbit-Setup.ewz"
for binary in "$cli" "$bridge" "$gui"; do
    [[ -f "$binary" && -x "$binary" ]] || fail "Missing executable $binary."
    archs=$(lipo -archs "$binary") || fail "Could not read Mach-O architectures for $binary."
    [[ "$archs" == "$expected_arch" ]] || fail "$binary contains $archs, expected $expected_arch."
    printf 'PASS %s is executable and contains %s\n' "${binary#"$kit/"}" "$archs"
done

read_plist() {
    /usr/libexec/PlistBuddy -c "Print $1" "$plist"
}

plutil -lint "$plist"
[[ "$(read_plist :CFBundleIdentifier)" == com.batchrouter.ExeWiz ]] || fail "Unexpected bundle identifier."
[[ "$(read_plist :CFBundlePackageType)" == APPL ]] || fail "Missing APPL bundle type."
[[ "$(read_plist :CFBundleExecutable)" == ExeWiz ]] || fail "Finder entry does not point to the Swift bridge."
icon=$(read_plist :CFBundleIconFile)
[[ "$icon" == ExeWiz.icns && -s "$app/Contents/Resources/$icon" ]] || fail "Missing ExeWiz application icon."
version=$(read_plist :CFBundleShortVersionString)
[[ -n "$version" ]] || fail "Missing preview bundle version."
uti=$(read_plist :UTExportedTypeDeclarations:0:UTTypeIdentifier)
[[ "$uti" == com.batchrouter.exewiz.package ]] || fail "Unexpected exported package type."
[[ "$(read_plist :CFBundleDocumentTypes:0:LSItemContentTypes:0)" == "$uti" ]] \
    || fail "Finder declaration does not use the exported package type."
[[ "$(read_plist :CFBundleDocumentTypes:0:CFBundleTypeRole)" == Viewer ]] || fail "Missing package viewer role."
tags=$(read_plist :UTExportedTypeDeclarations:0:UTTypeTagSpecification:public.filename-extension)
for extension in ewz ewiz; do
    grep -Eq "^[[:space:]]*$extension[[:space:]]*$" <<< "$tags" || fail "Missing .$extension document extension."
done
printf 'PASS Bundle metadata declares both .ewz and .ewiz for Finder\n'

codesign --verify --deep --strict --verbose=2 "$app"
codesign --verify --strict "$gui"
signature=$(codesign --display --verbose=2 "$app" 2>&1) || fail "Could not read the app signature."
if grep -Fxq 'Signature=adhoc' <<< "$signature"; then
    printf 'PASS Valid ad-hoc app signature and nested GUI signature\n'
else
    printf 'PASS Valid app and nested GUI signatures\n'
fi

cli_version=$("$cli" --version)
[[ "${cli_version##* }" == "$version" ]] || fail "CLI version '$cli_version' differs from the app version '$version'."
printf 'PASS CLI starts and matches bundled version %s\n' "$version"

mkdir "$samples"
(
    # `|| fail` turns off errexit in here, so chain the steps explicitly.
    cd "$repo" &&
    "$cli" pack examples/orbit.json -o "$orbit" --test &&
    "$cli" quick examples/Orbit --name Orbit --id org.exewiz.orbit --install -o "$installer" --test &&
    "$cli" build examples/portable/Counter --name "Visit Counter" --id org.exewiz.counter -o "$samples/VisitCounter.ewz" --test &&
    "$cli" build examples/portable/Greeting/main.wat --name "Hello WASI" --id org.exewiz.greeting -o "$samples/HelloWasi.ewz" --test
) || fail "The kit's CLI could not build the sample packages."
printf 'PASS The kit CLI built and tested the four sample packages\n'
legacy="$samples/Orbit legacy.ewiz"
cp "$orbit" "$legacy"
"$cli" test "$orbit" --json > "$stage/orbit-report.json"
"$cli" test "$legacy" --json > "$stage/legacy-report.json"
cmp "$stage/orbit-report.json" "$stage/legacy-report.json" || fail "Identical packages produced different reports."
grep -Eq '"ok"[[:space:]]*:[[:space:]]*true' "$stage/orbit-report.json" || fail "Orbit report did not succeed."
grep -Eq '"executed"[[:space:]]*:[[:space:]]*false' "$stage/orbit-report.json" || fail "Orbit report did not confirm verification without execution."
"$cli" test "$installer"
printf 'PASS Both extensions verify and stage the same Orbit package without execution\n'

before_install=$("$cli" list)
[[ "$before_install" == '[]' ]] || fail "The isolated library is unexpectedly populated."
original="$stage/original-install.ewz"
cp "$installer" "$original"
"$cli" install "$installer" --yes
"$cli" list > "$stage/installed.json"
grep -Eq '"id"[[:space:]]*:[[:space:]]*"org\.exewiz\.orbit"' "$stage/installed.json" || fail "Orbit is missing from the test library."
grep -Eq '"installed"[[:space:]]*:[[:space:]]*true' "$stage/installed.json" || fail "Orbit is not marked installed."
copies=("$EXEWIZ_HOME"/apps/*.ewiz)
[[ "${#copies[@]}" -eq 1 && -f "${copies[0]}" ]] || fail "Expected exactly one managed package in the isolated profile."
cmp "${copies[0]}" "$original" || fail "The managed copy differs from the original installer."
printf 'PASS Install and list created one verified copy in the isolated profile\n'

"$cli" remove org.exewiz.orbit --yes
after_remove=$("$cli" list)
[[ "$after_remove" == '[]' && ! -e "${copies[0]}" ]] || fail "Orbit remains in the test library."
cmp "$installer" "$original" || fail "The original installer changed."
printf 'PASS Remove cleared the managed copy and preserved the original installer\n'
"$cli" doctor "$samples/VisitCounter.ewz"
"$cli" run "$samples/VisitCounter.ewz" --yes > "$stage/first.txt"
"$cli" run "$samples/VisitCounter.ewz" --yes > "$stage/second.txt"
grep -Fq '1 time(s)' "$stage/first.txt" || fail "First Lua launch did not start at one."
grep -Fq '2 time(s)' "$stage/second.txt" || fail "Lua did not persist its counter."
"$cli" run "$samples/HelloWasi.ewz" --yes > "$stage/wasi.txt"
grep -Fq 'Hello from ExeWiz!' "$stage/wasi.txt" || fail "WASI greeting did not run."
printf 'PASS Lua saves and WebAssembly command output in the isolated profile\n'
printf 'macOS smoke test passed on %s. Live GUI, Finder association, Gatekeeper and notarization still require separate checks.\n' "$expected_arch"
