#!/usr/bin/env bash
# Test a trusted local ExeWiz deb and one pinned Wiz package on a private X server.
set -euo pipefail
if (( $# != 2 )); then
    echo "Usage: bash scripts/menu_sandbox.sh PATH.deb APP-Setup.ewz" >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
app=$(basename "$2")
[[ "$app" =~ ^[A-Za-z]+Wiz-Setup\.ewz$ && -f "$2" && -f "$1" ]]
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
dpkg-deb -x "$1" "$work/deb"
kit=$work/deb/usr
update-mime-database "$kit/share/mime"
update-desktop-database "$kit/share/applications"
printf 'test:x:%s:%s:Test:/home/test:/bin/bash\n' "$(id -u)" "$(id -g)" > "$work/passwd"
printf 'test:x:%s:\n' "$(id -g)" > "$work/group"

# Supply system dependencies without exposing host profiles, devices, PIDs or networking.
args=(--ro-bind /usr /system --symlink usr/bin /bin --symlink usr/lib /lib --symlink /system/lib64 /lib64)
for dir in bin sbin share libexec lib64; do
    args+=(--symlink "/system/$dir" "/usr/$dir")
done
for lib in /usr/lib/*; do
    [[ "$lib" == /usr/lib/exewiz ]] || args+=(--symlink "/system/lib/${lib##*/}" "$lib")
done
for config in fonts ld.so.cache localtime alternatives; do
    args+=(--ro-bind-try "/etc/$config" "/etc/$config")
done
# Optional unpacked Xvfb/xdotool distribution for machines without system packages.
if [[ -n ${X11_TOOLS_USR:-} ]]; then
    args+=(--ro-bind "$X11_TOOLS_USR" /tools)
fi
timeout 300 bwrap --new-session --unshare-all --die-with-parent --cap-drop ALL "${args[@]}" \
    --ro-bind "$kit/lib/exewiz" /usr/lib/exewiz --ro-bind "$kit/share" /kit/share \
    --ro-bind "$2" "/candidates/$app" --ro-bind "$root/scripts/check_menu_linux.py" /test.py \
    --ro-bind "$root/research/results/linux-menu.tsv" /results.tsv \
    --ro-bind "$work/passwd" /etc/passwd --ro-bind "$work/group" /etc/group \
    --dev /dev --proc /proc --tmpfs /tmp --tmpfs /var --tmpfs /home --dir /run --dir /home/test \
    --clearenv --setenv HOME /home/test --setenv PATH /usr/lib/exewiz:/tools/bin:/usr/bin \
    --setenv LD_LIBRARY_PATH /tools/lib/x86_64-linux-gnu --setenv XDG_RUNTIME_DIR /run/wiz \
    --setenv XDG_DATA_DIRS /kit/share:/usr/share --setenv GIO_USE_VFS local --setenv LC_ALL C.UTF-8 \
    --setenv LIBGL_ALWAYS_SOFTWARE 1 --chdir /home/test /bin/bash -ec '
        mkdir -m 700 /run/wiz
        mkdir -p .config .local/share/applications
        dbus-uuidgen --ensure=/etc/machine-id
        exec xvfb-run -a -s "-screen 0 1280x920x24 -noreset -nolisten tcp" dbus-run-session -- python3 -IB /test.py "$1"
    ' sh "/candidates/$app"
