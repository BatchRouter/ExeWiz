#!/usr/bin/env bash
# Run only the reviewed Sum comparison in a fresh Linux namespace.
set -euo pipefail
if [[ $# != 1 && ( $# != 2 || ${2:-} != --dependencies ) ]]; then
    echo "Usage: $0 /path/to/ewiz [--dependencies]" >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/../../.." && pwd)
timeout 300 bwrap --die-with-parent --new-session --unshare-all --cap-drop ALL \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /work --tmpfs /home \
    --symlink "$(realpath "$(command -v cc)")" /tools/cc --symlink "$(realpath "$(command -v c++)")" /tools/c++ \
    --ro-bind "$(rustc --print sysroot)" /rust --ro-bind "$(go env GOROOT)" /go \
    --ro-bind "$(realpath -- "$1")" /ewiz \
    --ro-bind "$root/scripts/check_source.py" /src/scripts/check_source.py \
    --ro-bind "$root/scripts/inspect_source_linux.py" /src/scripts/inspect_source_linux.py \
    --ro-bind "$root/research/native/sum" /src/research/native/sum \
    --clearenv --setenv HOME /home --setenv PATH /tools:/rust/bin:/go/bin:/usr/bin \
    --setenv GOCACHE /home/cache --setenv GOMAXPROCS 4 --setenv GOTELEMETRY off \
    --setenv LC_ALL C.UTF-8 --chdir /work /bin/sh -eu -c '
        test ! -e /home/cache
        cat /proc/net/dev >&2
        rustc --version >&2
        go version >&2
        cc --version | head -1 >&2
        c++ --version | head -1 >&2
        if [ "$1" = --dependencies ]; then
            exec python3 -B /src/scripts/inspect_source_linux.py /ewiz
        fi
        python3 -B /src/scripts/check_source.py /ewiz --report /work/results.json >&2
        cat /work/results.json' sh "${2:-}"
