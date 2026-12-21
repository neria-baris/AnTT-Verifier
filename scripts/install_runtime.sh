#!/usr/bin/env bash
# Install the hit-verifier runtime inside the Linux host. Run as root, repeatable:
#   install_runtime.sh [--library-sha256 HEX --verifier-revision ID] [--user NAME] [BINARY]
# Without the two approval values no manifest is written (an existing one is removed), so
# runtime authentication keeps rejecting every profile. HIT_INSTALL_PREFIX stages the files
# under another directory for tests: no root, no ownership change, no systemd.
set -euo pipefail
umask 022

APPROVED_SHA256=69a06fcafb817f8f7c3624d61cb892f64c48dd4d3a0ac9ab0685a3e6bd904e8d
REVISION=3237c1496bb7566637d2bacf51c67d8c984d4e56
PREFIX=${HIT_INSTALL_PREFIX:-}
LIB=/usr/local/lib/hit-verifier
MANIFEST=/etc/hit-verifier/approved-runtime.json
UNIT=hit-verifier-cgroup.service

die() { echo "install_runtime: $*" >&2; exit 1; }
digest() { sha256sum -- "$1" | cut -d' ' -f1; }

library='' verifier='' user=neriabaris binary=''
while [ $# -gt 0 ]; do
    case $1 in
        --library-sha256) library=${2:?}; shift 2 ;;
        --verifier-revision) verifier=${2:?}; shift 2 ;;
        --user) user=${2:?}; shift 2 ;;
        -*) die "unknown option $1" ;;
        *) binary=$1; shift ;;
    esac
done
binary=${binary:-/home/$user/antt-build/rattle/antt/target/release/antt-core}
if [ -n "$library$verifier" ]; then
    [[ $library =~ ^[0-9a-f]{64}$ ]] || die "--library-sha256 must be 64 lower-case hex digits"
    [[ $verifier =~ ^[0-9A-Za-z._-]+$ ]] || die "--verifier-revision is missing or malformed"
fi
project=$(cd "$(dirname "$0")/.." && pwd)
[ "$(digest "$binary")" = "$APPROVED_SHA256" ] || die "checker digest is not the approved one: $binary"
uid=$(id -u "$user")
if [ -z "$PREFIX" ]; then
    [ "$(id -u)" = 0 ] || die "must run as root"
    command -v bwrap >/dev/null || die "bubblewrap is not installed"
    for directory in /usr/local/lib /etc "$LIB" "$(dirname "$MANIFEST")"; do
        [ ! -L "$directory" ] || die "symbolic link in a trusted path: $directory"
    done
fi

install -d -m 755 "$PREFIX$LIB" "$PREFIX$(dirname "$MANIFEST")"
staging=$(mktemp -d "$PREFIX$LIB/.staging.XXXXXX")
trap 'rm -rf "$staging"' EXIT
install -m 755 "$binary" "$staging/antt-core"
install -m 644 "$project/src/hit_verifier/linux_runner.py" "$project/uv.lock" "$staging/"
# The source binary is user-writable: what counts is the digest of the copy.
[ "$(digest "$staging/antt-core")" = "$APPROVED_SHA256" ] || die "checker changed while copying"
runner_sha256=$(digest "$staging/linux_runner.py")
lock_sha256=$(digest "$staging/uv.lock")
rm -f "$PREFIX$MANIFEST"
mv -f "$staging/antt-core" "$staging/linux_runner.py" "$staging/uv.lock" "$PREFIX$LIB/"

if [ -n "$library" ]; then
    cat >"$staging/manifest" <<JSON
{"revision":"$REVISION","binary_sha256":"$APPROVED_SHA256","library_sha256":"$library",
"verifier_revision":"$verifier","lock_sha256":"$lock_sha256",
"limits":{"wall_ms":60000,"process_bytes":4294967296,"steps":10000000,"stream_bytes":4194304},
"binary_path":"$LIB/antt-core","lock_path":"$LIB/uv.lock","runner_path":"$LIB/linux_runner.py",
"runner_sha256":"$runner_sha256"}
JSON
    install -m 644 "$staging/manifest" "$PREFIX$MANIFEST"
else
    echo "no manifest written: library sha256 and verifier revision were not supplied"
fi

if [ -z "$PREFIX" ]; then
    parent=/sys/fs/cgroup/user.slice/user-$uid.slice/user@$uid.service/hit-runner
    cat >"/etc/systemd/system/$UNIT" <<UNITFILE
[Unit]
Description=hit-verifier delegated cgroup v2 parent (memory, pids)
Requires=user@$uid.service
After=user@$uid.service
PartOf=user@$uid.service

[Service]
Type=oneshot
RemainAfterExit=yes
User=$user
ExecStart=/bin/mkdir -p $parent
ExecStart=/bin/sh -c 'echo "+memory +pids" > $parent/cgroup.subtree_control'
ExecStop=-/bin/rmdir $parent

[Install]
WantedBy=multi-user.target
UNITFILE
    chmod 644 "/etc/systemd/system/$UNIT"
    systemctl daemon-reload
    systemctl enable "$UNIT"
    systemctl restart "$UNIT"
fi
echo "binary  $APPROVED_SHA256"
echo "runner  $runner_sha256"
echo "lock    $lock_sha256"
