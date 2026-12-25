#!/usr/bin/env bash
# Run only reviewed ExeWiz and Go inputs in a disposable Linux x64 namespace.
set -euo pipefail
if [[ $# != 2 || $(uname -sm) != 'Linux x86_64' ]]; then
    echo "Usage on Linux x64: $0 /path/to/ewiz go1.27.3.linux-amd64.tar.gz" >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
ewiz=$(realpath -e -- "$1")
archive=$(realpath -e -- "$2")
[[ -x $ewiz && -f $ewiz && -f $archive ]]
# Expose the host's runtime libraries and a few utilities. No preinstalled
# Go tree, user configuration, package manager or compiler cache is mounted.
binds=()
for cmd in dash cat tar gzip grep sha256sum; do
    binds+=(--ro-bind "/usr/bin/$cmd" "/bin/$cmd")
done
timeout 240 bwrap --die-with-parent --new-session --unshare-all --cap-drop ALL \
    --ro-bind /usr/lib/x86_64-linux-gnu /lib/x86_64-linux-gnu --ro-bind /usr/lib64 /lib64 \
    --dir /usr/lib --symlink /lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu \
    "${binds[@]}" --proc /proc --dev /dev --size 1073741824 --tmpfs /work \
    --symlink /work /tmp --ro-bind "$ewiz" /ewiz --ro-bind "$archive" /pack.tar.gz \
    --ro-bind "$root/research/native/utf8count/main.go" /count.go \
    --clearenv --setenv HOME /work/home --setenv PATH /work/go/bin:/bin \
    --setenv EXEWIZ_HOME /work/profile --setenv GOCACHE /work/cache \
    --setenv GOTELEMETRY off --setenv GOMAXPROCS 4 --chdir /work /bin/dash -eu <<'SHELL'
test ! -e /work/cache
if command -v go; then exit 1; fi
cat /proc/net/dev
/ewiz lab pack-go /count.go Count.ewz
digest=cb4309c5f90dc8d3ab26e43a78cd43fc6a3fb3a02dfab440da37744ad25530cf
build() { /ewiz lab compile-go Count.ewz --sha256 "$digest" "$1"; }
if build missing 2>diagnostic; then exit 1; fi
grep -F 'Install the native Go toolchain' diagnostic
test ! -e missing
# Verify a private copy before extraction. No other process can change its bytes.
cat /pack.tar.gz > toolchain.tar.gz
echo '65efbc80fdc1fa2cd2631cad5b481777a68e8725f34e89f50fc6ac714e379b40  toolchain.tar.gz' | sha256sum -c -
tar -xzf toolchain.tar.gz --no-same-owner
test "$(go version)" = 'go version go1.27.3 linux/amd64'
test ! -e /work/cache
build Count
build Warm
test "$(printf 'Å雪🧭' | ./Count)" = '9 bytes, 3 code points'
test "$(printf 'Å雪🧭' | ./Warm)" = '9 bytes, 3 code points'
first=$(sha256sum Count)
second=$(sha256sum Warm)
test "${first%% *}" = "${second%% *}"
printf '%s\n%s\n' "$first" "$second"
echo 'PASS offline Go provisioning, cold and warm compilation, UTF-8 count'
SHELL
