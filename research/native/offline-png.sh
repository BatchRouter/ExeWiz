#!/usr/bin/env bash
set -euo pipefail
# Linux x64 developer experiment with an existing Go toolchain. Use trusted inputs.
if [[ $# != 3 ]]; then
    echo "Usage: $0 /path/to/ewiz PNGInfo.ewz image.png" >&2
    exit 2
fi
ewiz=$(realpath -- "$1")
package=$(realpath -- "$2")
input=$(realpath -- "$3")
timeout 180 bwrap --die-with-parent --new-session --unshare-all --cap-drop ALL \
 --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
 --proc /proc --dev /dev --tmpfs /tmp --tmpfs /work --tmpfs /home \
 --ro-bind "$(go env GOROOT)" /go --ro-bind "$ewiz" /ewiz --ro-bind "$package" /app.ewz \
 --ro-bind "$input" /input.png --clearenv --setenv HOME /home --setenv PATH /go/bin:/usr/bin \
 --setenv EXEWIZ_HOME /home/profile --setenv GOCACHE /home/cache --setenv GOMAXPROCS 4 \
 --setenv GOTELEMETRY off --chdir /work /bin/sh -eu -c '
 test ! -e /home/cache
 cat /proc/net/dev
 go version
 /ewiz lab compile-go /app.ewz --sha256 d0000e4dc9c1f204c8d8a4eaa46771b391051796a685d6f1ea717253178703b6 PNGInfo
 sha256sum PNGInfo
 ./PNGInfo < /input.png'
