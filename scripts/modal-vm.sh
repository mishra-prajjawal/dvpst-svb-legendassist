#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == preview ]]; then
    export VERIFY_MODAL_PREVIEW=1 VERIFY_PREVIEW=1 VERIFY_WEB_API_BASE=/api
    make verify-web
    exit
fi
[[ ${1:-} == qualify ]]
mapfile -t cpu < <(python3 -c 'import os; print(*sorted(os.sched_getaffinity(0)), sep="\n")')
if (( ${#cpu[@]} < 3 )); then
    printf 'Expected at least three schedulable CPUs, found %s\n' "${#cpu[@]}" >&2
    exit 1
fi
export VERIFY_API_CPUSET=${cpu[0]} VERIFY_DB_CPUSET=${cpu[1]}
serial_infrastructure=false
if (( ${#cpu[@]} >= 6 )); then
    export VERIFY_VALKEY_CPUSET=${cpu[2]} VERIFY_KAFKA_CPUSET=${cpu[3]}
    runner_cpu="${cpu[4]},${cpu[5]}"
else
    serial_infrastructure=true
    export VERIFY_VALKEY_CPUSET=${cpu[0]} VERIFY_KAFKA_CPUSET=${cpu[0]}
    runner_cpu=${cpu[2]}
fi
printf 'VM schedulable CPUs %s; separate infrastructure phases %s\n' "${#cpu[@]}" "$serial_infrastructure"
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
taskset -pc "$runner_cpu" "$$"
docker build -f scripts/modal-browser.Dockerfile -t credevia-modal-browser .
result=0
VERIFY_RECOVERY=1 VERIFY_STAGING_SQL=1 VERIFY_BROWSER_CONTAINER=1 VERIFY_LIGHTHOUSE=1 make verify-web || result=1
find "$VERIFY_DB_DISK/data" -mindepth 1 -delete
if [[ $serial_infrastructure == true ]]; then
    bash scripts/verify.sh --valkey || result=1
    find "$VERIFY_DB_DISK/data" -mindepth 1 -delete
    bash scripts/verify.sh --kafka || result=1
else
    make verify || result=1
fi
find "$VERIFY_DB_DISK/data" -mindepth 1 -delete
VERIFY_API_TIMING=1 VERIFY_API_MEMORY=500000000 VERIFY_QUALIFY=1 make verify-backend || result=1
exit "$result"
