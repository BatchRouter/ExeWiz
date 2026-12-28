#!/usr/bin/env bash
# Run only the reviewed C# fixture. The SDK and global package cache must be preinstalled.
set -euo pipefail
if [[ $# != 1 ]]; then
    echo "Usage: $0 /path/to/ewiz" >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/../../.." && pwd)
packs=${NUGET_PACKAGES:-${DOTNET_CLI_HOME:-$HOME}/.nuget/packages}
# NuGet resolves the current user when initializing its local configuration.
identity=$(mktemp -d)
trap 'rm -f "$identity/passwd" "$identity/group"; rmdir "$identity"' EXIT
printf 'tester:x:%s:%s::/home:/bin/sh\n' "$(id -u)" "$(id -g)" > "$identity/passwd"
printf 'tester:x:%s:\n' "$(id -g)" > "$identity/group"
timeout 300 bwrap --die-with-parent --new-session --unshare-all --cap-drop ALL \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
    --proc /proc --dev /dev --tmpfs /tmp --tmpfs /work --tmpfs /home \
    --ro-bind /etc/os-release /etc/os-release --ro-bind "$identity/passwd" /etc/passwd \
    --ro-bind "$identity/group" /etc/group \
    --ro-bind "$(dirname "$(realpath "$(command -v dotnet)")")" /dotnet \
    --ro-bind "$(realpath "$packs")" /packs --ro-bind "$(realpath -- "$1")" /ewiz \
    --ro-bind "$root/scripts/check_source.py" /src/scripts/check_source.py \
    --ro-bind "$root/research/native/sum" /src/research/native/sum \
    --ro-bind "$root/sdk/conformance/Tally.csproj" /src/sdk/conformance/Tally.csproj \
    --clearenv --setenv HOME /home --setenv PATH /dotnet:/usr/bin \
    --setenv DOTNET_CLI_TELEMETRY_OPTOUT 1 --setenv DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE true \
    --setenv NUGET_PACKAGES /packs --setenv LC_ALL C.UTF-8 --chdir /work /bin/sh -eu -c '
        cat /proc/net/dev >&2
        dotnet --version >&2
        python3 -B /src/scripts/check_source.py /ewiz --profile csharp --report /work/results.json >&2
        cat /work/results.json'
