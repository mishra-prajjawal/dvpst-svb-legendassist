#!/usr/bin/env bash
set -euo pipefail
mapfile -t cpu < <(python3 -c 'import os; print(*sorted(os.sched_getaffinity(0)), sep="\n")')
if (( ${#cpu[@]} != 6 )); then
    printf 'Expected six logical CPUs in the three-core Modal VM, found %s\n' "${#cpu[@]}" >&2
    exit 1
fi
export VERIFY_API_CPUSET=${cpu[0]} VERIFY_DB_CPUSET=${cpu[1]}
export VERIFY_VALKEY_CPUSET=${cpu[2]} VERIFY_KAFKA_CPUSET=${cpu[3]}
export VERIFY_API_CPUS=1 VERIFY_DB_CPUS=1 VERIFY_VALKEY_CPUS=1 VERIFY_KAFKA_CPUS=1
export VERIFY_API_NANOCPUS=1000000000 VERIFY_DB_NANOCPUS=1000000000
export VERIFY_VALKEY_NANOCPUS=1000000000 VERIFY_KAFKA_NANOCPUS=1000000000
export VERIFY_DB_DISK
VERIFY_DB_DISK=$(mktemp -d)
trap 'umount "$VERIFY_DB_DISK" 2>/dev/null || true' EXIT
truncate -s 1G "${VERIFY_DB_DISK}.img"
mkfs.ext4 -q -F "${VERIFY_DB_DISK}.img"
mount -o loop "${VERIFY_DB_DISK}.img" "$VERIFY_DB_DISK"
mkdir "$VERIFY_DB_DISK/data"
export VERIFY_API_MEMORY=1073741824
taskset -pc "${cpu[4]},${cpu[5]}" "$$"
# Docker publishes no external ports and the sandbox has no inbound tunnels.
VERIFY_RECOVERY=1 make verify-backend
find "$VERIFY_DB_DISK/data" -mindepth 1 -delete
make verify
find "$VERIFY_DB_DISK/data" -mindepth 1 -delete
VERIFY_API_TIMING=1 VERIFY_API_MEMORY=500000000 VERIFY_QUALIFY=1 make verify-backend
