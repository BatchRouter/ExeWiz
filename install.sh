#!/bin/sh
# Install the latest ExeWiz on Linux or macOS:
#   curl -fsSL https://github.com/BatchRouter/ExeWiz/releases/latest/download/install.sh | sh
# Set EXEWIZ_VERSION=0.5.1 to pick a version.
set -eu

repo="https://github.com/BatchRouter/ExeWiz"
say() { printf '%s\n' "$*"; }
die() { printf 'ExeWiz install: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "this needs '$1'"; }
need curl
need uname

case "$(uname -m)" in
    x86_64|amd64) arch=x64 ;;
    arm64|aarch64) arch=arm64 ;;
    *) die "unsupported processor $(uname -m)" ;;
esac

if [ -n "${EXEWIZ_VERSION:-}" ]; then
    version=${EXEWIZ_VERSION#v}
else
    # releases/latest redirects to .../tag/vX.Y.Z
    tag_url=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$repo/releases/latest") || die "cannot reach GitHub"
    version=${tag_url##*/v}
fi
case "$version" in [0-9]*.[0-9]*.[0-9]*) ;; *) die "could not find the latest version" ;; esac
base="$repo/releases/download/v$version"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM

fetch() {
    curl -fsSL --retry 3 -o "$tmp/$1" "$base/$1" || die "download failed: $1"
    curl -fsSL --retry 3 -o "$tmp/SHA256SUMS" "$base/SHA256SUMS" || die "download failed: SHA256SUMS"
    expected=$(awk -v f="$1" '{n=$2; sub(/^\*/, "", n)} n==f {print $1}' "$tmp/SHA256SUMS")
    [ -n "$expected" ] || die "$1 is not listed in SHA256SUMS"
    if command -v sha256sum >/dev/null 2>&1; then actual=$(sha256sum "$tmp/$1" | awk '{print $1}')
    else actual=$(shasum -a 256 "$tmp/$1" | awk '{print $1}'); fi
    [ "$expected" = "$actual" ] || die "checksum mismatch for $1"
}

sudo_cmd() {
    if [ "$(id -u)" -eq 0 ]; then "$@"
    elif command -v sudo >/dev/null 2>&1; then sudo "$@"
    else return 1; fi
}

say "Installing ExeWiz $version for $(uname -s) $arch..."

case "$(uname -s)" in
Darwin)
    file="ExeWiz-$version-macos-$arch.dmg"
    fetch "$file"
    mnt="$tmp/mnt"; mkdir "$mnt"
    hdiutil attach -nobrowse -readonly -quiet -mountpoint "$mnt" "$tmp/$file"
    dest=/Applications
    [ -w "$dest" ] || dest="$HOME/Applications"
    mkdir -p "$dest"
    rm -rf "$dest/ExeWiz.app"
    ditto "$mnt/ExeWiz.app" "$dest/ExeWiz.app"
    hdiutil detach -quiet "$mnt"
    cli="$dest/ExeWiz.app/Contents/MacOS/ewiz"
    if [ -w /usr/local/bin ]; then bindir=/usr/local/bin; else bindir="$HOME/.local/bin"; mkdir -p "$bindir"; fi
    ln -sf "$cli" "$bindir/ewiz"
    # Let macOS know the app opens .ewz files.
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$dest/ExeWiz.app" 2>/dev/null || true
    say "Installed $dest/ExeWiz.app and $bindir/ewiz"
    ;;
Linux)
    if command -v apt-get >/dev/null 2>&1 && command -v dpkg >/dev/null 2>&1; then
        file="ExeWiz-$version-linux-$arch.deb"; fetch "$file"
        chmod 644 "$tmp/$file"
        # A stale package list makes apt ask the mirror for versions it no longer has.
        sudo_cmd apt-get update -qq || say "apt-get update failed; trying the install anyway"
        sudo_cmd apt-get install -y "$tmp/$file" || die "apt could not install $file (run as root or install sudo)"
        bindir=/usr/bin
    elif command -v dnf >/dev/null 2>&1 || command -v yum >/dev/null 2>&1 || command -v zypper >/dev/null 2>&1; then
        file="ExeWiz-$version-linux-$arch.rpm"; fetch "$file"
        if command -v dnf >/dev/null 2>&1; then sudo_cmd dnf install -y "$tmp/$file"
        elif command -v zypper >/dev/null 2>&1; then sudo_cmd zypper --non-interactive install --allow-unsigned-rpm "$tmp/$file"
        else sudo_cmd yum install -y "$tmp/$file"; fi || die "could not install $file (run as root or install sudo)"
        bindir=/usr/bin
    else
        # No package manager we know: per-user install from the portable kit.
        file="ExeWiz-$version-linux-$arch.tar.gz"; fetch "$file"
        dest="$HOME/.local/lib/exewiz"; bindir="$HOME/.local/bin"
        rm -rf "$dest"; mkdir -p "$dest" "$bindir"
        tar -xzf "$tmp/$file" -C "$dest"
        ln -sf "$dest/ewiz" "$bindir/ewiz"
        ln -sf "$dest/ExeWiz" "$bindir/exewiz"
    fi
    say "Installed ExeWiz with $file"
    ;;
*) die "unsupported system $(uname -s); on Windows use install.ps1" ;;
esac

case ":$PATH:" in *":$bindir:"*) ;; *) say "Add $bindir to your PATH to use the ewiz command." ;; esac
say "Done. Double-click any .ewz file to run it, or run: ewiz --help"
