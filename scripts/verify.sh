#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
openssl rand -hex 32 > "$scratch/pg-password"
chmod 0444 "$scratch/pg-password"
export VERIFY_PG_FILE="$scratch/pg-password"
export VERIFY_SHA=${VERIFY_CANDIDATE_SHA:-$(git rev-parse HEAD)}
suffix=${scratch##*.}
suffix=${suffix,,}
export VERIFY_RUN_ID="verify-${suffix//[^a-z0-9]/}"
profiles=(--profile tools)
services=(db)
case "${1:-}" in
    --core) ;;
    --valkey) profiles+=(--profile cache); services+=(valkey) ;;
    --kafka) profiles+=(--profile streaming); services+=(kafka) ;;
    ""|--config) profiles+=(--profile cache --profile streaming); services+=(valkey kafka) ;;
    *) exit 2 ;;
esac
compose=(docker compose --env-file /dev/null --project-name "credevia-${VERIFY_RUN_ID,,}" "${profiles[@]}")
if [[ -n ${VERIFY_DB_DISK:-} ]]; then
    compose+=(-f compose.yaml -f scripts/compose-quota.yaml)
fi

cleanup() {
    local status=$?
    if ((status)); then
        "${compose[@]}" ps -a || true
        "${compose[@]}" logs --tail 20 db kafka valkey 2>/dev/null || true
    fi
    "${compose[@]}" down -v --remove-orphans --rmi local >/dev/null
    rm -rf -- "$scratch"
    exit "$status"
}
trap cleanup EXIT

if [[ ${1:-} == --config ]]; then
    trap 'rm -rf -- "$scratch"' EXIT
    "${compose[@]}" config --quiet
    exit
fi

"${compose[@]}" build verify
"${compose[@]}" up -d --wait --wait-timeout 240 "${services[@]}"
runner() { "${compose[@]}" run --no-deps --rm -T verify "$@"; }

probe() {
    local name=$1 start elapsed status=passed
    shift
    runner reserve-offline "$name"
    start=$(python3 -c 'import time; print(time.monotonic_ns())')
    "$@" || status=failed
    elapsed=$(python3 -c 'import sys, time; print((time.monotonic_ns() - int(sys.argv[1])) // 1000000)' "$start")
    runner record-offline "$name" "$elapsed" "$status"
    [[ $status == passed ]]
}

limits() {
    local name cpu ram id
    while read -r name cpu ram; do
        id=$("${compose[@]}" ps -q "$name") || return
        [[ $(docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}' "$id") == "$cpu $ram" ]] || return 1
    done <<< "$1"
    "${compose[@]}" config --format json | python3 -c 'import json, sys; s=json.load(sys.stdin)["services"]["verify"]; assert float(s["cpus"]) == 0.15 and s["mem_limit"] == "536870912"'
}

valkey() {
    local result
    "${compose[@]}" exec -T valkey valkey-cli SET smoke synthetic EX 2 | grep -qx OK || return
    "${compose[@]}" exec -T valkey valkey-cli GET smoke | grep -qx synthetic || return
    sleep 2
    result=$("${compose[@]}" exec -T valkey valkey-cli --raw GET smoke) || return
    [[ -z $result ]] || return 1
    "${compose[@]}" exec -T valkey valkey-cli --raw CONFIG GET maxmemory-policy | grep -qx allkeys-lru
}

kafka() {
    local -a broker=("${compose[@]}" exec -T kafka)
    local bin=/opt/kafka/bin
    timeout 75 "${broker[@]}" "$bin/kafka-topics.sh" --bootstrap-server kafka:9092 --create       --topic credevia.verify --partitions 2 --replication-factor 1 --config retention.ms=259200000 || return
    timeout 45 "${broker[@]}" "$bin/kafka-configs.sh" --bootstrap-server kafka:9092 --alter       --entity-type clients --entity-default --add-config producer_byte_rate=128000,consumer_byte_rate=128000 || return
    timeout 45 "${broker[@]}" "$bin/kafka-topics.sh" --bootstrap-server kafka:9092 --describe       --topic credevia.verify | grep -F 'PartitionCount: 2' | grep -Fq 'retention.ms=259200000' || return
    printf '%s\n' synthetic | timeout 45 "${broker[@]}" "$bin/kafka-console-producer.sh"       --bootstrap-server kafka:9092 --topic credevia.verify || return
    timeout 60 "${broker[@]}" "$bin/kafka-console-consumer.sh" --bootstrap-server kafka:9092       --topic credevia.verify --from-beginning --max-messages 1 --timeout-ms 20000 | grep -qx synthetic
}

runner migrate
runner migrate
runner core
caps="db ${VERIFY_DB_NANOCPUS:-300000000} 1073741824"
if (( ${#services[@]} > 1 )); then
    for service in "${services[@]:1}"; do
        case "$service" in
            valkey)
                caps+=$'\n'"valkey ${VERIFY_VALKEY_NANOCPUS:-100000000} 1073741824"
                probe valkey-expiry valkey
                ;;
            kafka)
                caps+=$'\n'"kafka ${VERIFY_KAFKA_NANOCPUS:-450000000} 1073741824"
                probe kafka-roundtrip kafka
                ;;
        esac
    done
fi
probe docker-resource-limits limits "$caps"
printf '\nResource snapshot and cgroup memory peaks (bytes)\n'
mapfile -t running < <("${compose[@]}" ps -q)
docker stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}' "${running[@]}"
for service in "${services[@]}"; do
    peak=$("${compose[@]}" exec -T "$service" cat /sys/fs/cgroup/memory.peak 2>/dev/null) || peak=unavailable
    printf '%s memory_peak=%s\n' "$service" "$peak"
done
if (( ${#services[@]} > 1 )); then
    "${compose[@]}" stop "${services[@]:1}"
fi
"${compose[@]}" restart db
"${compose[@]}" up -d --wait --wait-timeout 45 db
runner persistence
