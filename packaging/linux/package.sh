#!/usr/bin/env bash
# Build ExeWiz .deb and .rpm installers from already built release binaries.
# Usage: package.sh <version> <x64|arm64> <dir with ExeWiz and ewiz> <output dir>
set -euo pipefail
[[ $# -eq 4 ]] || { echo "Usage: $0 <version> <x64|arm64> <binary dir> <output dir>" >&2; exit 2; }
version=$1 arch=$2 bin=$3 out=$4
case "$arch" in
    x64) deb_arch=amd64 rpm_arch=x86_64 ;;
    arm64) deb_arch=arm64 rpm_arch=aarch64 ;;
    *) echo "Unknown architecture $arch" >&2; exit 2 ;;
esac
root=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$out"; out=$(cd "$out" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
tree="$work/tree"

install -Dm755 "$bin/ExeWiz" "$tree/usr/lib/exewiz/ExeWiz"
install -Dm755 "$bin/ewiz" "$tree/usr/lib/exewiz/ewiz"
mkdir -p "$tree/usr/bin"
ln -s ../lib/exewiz/ExeWiz "$tree/usr/bin/exewiz"
ln -s ../lib/exewiz/ewiz "$tree/usr/bin/ewiz"
install -Dm644 "$root/site/assets/exewiz.svg" "$tree/usr/share/icons/hicolor/scalable/apps/com.batchrouter.ExeWiz.svg"
install -Dm644 "$root/LICENSE" "$tree/usr/share/doc/exewiz/LICENSE"
install -Dm644 "$root/NOTICE" "$tree/usr/share/doc/exewiz/NOTICE"
cp -r "$root/notices" "$tree/usr/share/doc/exewiz/notices"
# Same desktop-file name and MIME type the app's own Register button writes, so the two agree.
install -Dm644 /dev/stdin "$tree/usr/share/applications/com.batchrouter.ExeWiz.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=ExeWiz
Comment=Run .ewz apps and make packages
Exec=/usr/lib/exewiz/ExeWiz %f
Icon=com.batchrouter.ExeWiz
Terminal=false
Categories=Utility;
MimeType=application/x-exewiz;
DESKTOP
install -Dm644 /dev/stdin "$tree/usr/share/mime/packages/com.batchrouter.ExeWiz.xml" <<'MIME'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-exewiz">
    <comment>ExeWiz package</comment>
    <glob pattern="*.ewz" weight="80"/>
    <glob pattern="*.ewiz" weight="80"/>
  </mime-type>
</mime-info>
MIME

refresh='command -v update-mime-database >/dev/null && update-mime-database /usr/share/mime || true
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true'

# .deb
deb="$work/deb"; cp -a "$tree" "$deb"; mkdir -p "$deb/DEBIAN"
size=$(du -sk "$deb/usr" | cut -f1)
cat > "$deb/DEBIAN/control" <<CONTROL
Package: exewiz
Version: $version
Architecture: $deb_arch
Maintainer: BatchRouter <https://github.com/BatchRouter/ExeWiz>
Installed-Size: $size
Depends: libc6 (>= 2.35), libgl1, libxkbcommon0
Recommends: xdg-utils, zenity
Section: utils
Priority: optional
Homepage: https://github.com/BatchRouter/ExeWiz
Description: Run .ewz app packages with a double-click
 ExeWiz runs .ewz apps with a double-click and ships the ewiz command-line tool for building
 and running portable .ewz application packages.
CONTROL
for hook in postinst postrm; do printf '#!/bin/sh\nset -e\n%s\n' "$refresh" > "$deb/DEBIAN/$hook"; chmod 755 "$deb/DEBIAN/$hook"; done
dpkg-deb --root-owner-group --build "$deb" "$out/ExeWiz-$version-linux-$arch.deb"

# .rpm
if command -v rpmbuild >/dev/null; then
    top="$work/rpm"; mkdir -p "$top"/{BUILD,RPMS,SPECS,SOURCES,SRPMS}
    cat > "$top/SPECS/exewiz.spec" <<SPEC
Name: exewiz
Version: $version
Release: 1
Summary: Run .ewz app packages with a double-click
License: See /usr/share/doc/exewiz/LICENSE
URL: https://github.com/BatchRouter/ExeWiz
BuildArch: $rpm_arch
AutoReqProv: no
Requires: glibc >= 2.35, libxkbcommon
Recommends: zenity
%define _build_id_links none
%description
ExeWiz runs .ewz apps with a double-click and ships the ewiz command-line tool for building
and running portable .ewz application packages.
%install
cp -a $tree/. %{buildroot}/
%post
$refresh
%postun
$refresh
%files
/usr/lib/exewiz
/usr/bin/exewiz
/usr/bin/ewiz
/usr/share/applications/com.batchrouter.ExeWiz.desktop
/usr/share/mime/packages/com.batchrouter.ExeWiz.xml
/usr/share/icons/hicolor/scalable/apps/com.batchrouter.ExeWiz.svg
/usr/share/doc/exewiz
SPEC
    rpmbuild --define "_topdir $top" --target "$rpm_arch" -bb "$top/SPECS/exewiz.spec" >/dev/null
    cp "$top"/RPMS/*/exewiz-*.rpm "$out/ExeWiz-$version-linux-$arch.rpm"
fi
ls -l "$out"
