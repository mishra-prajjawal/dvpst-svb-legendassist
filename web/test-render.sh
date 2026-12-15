#!/usr/bin/env bash
# Never point load.mjs at a shared service. It resets the demo after the run.
set -euo pipefail
cd "$(dirname "$0")/.."
image=foodconnect:ui-check
if [[ ${1:-} != --reuse-image ]]; then
  docker build --tag "$image" .
fi
port=${TEST_PORT:-19858}
export TEST_URL="http://127.0.0.1:$port"
cpu=${TEST_CPU:-0.10}
memory=${TEST_MEMORY:-512000000}
id=$(docker run --detach --cpus="$cpu" --memory="$memory" --memory-swap="$memory" \
  --publish "127.0.0.1:$port:10000" --env PORT=10000 --env ORIGIN="$TEST_URL" --env ENABLE_AI=false "$image")
trap 'docker rm --force "$id" >/dev/null' EXIT
docker inspect --format 'Image {{.Image}} CPU nanocores {{.HostConfig.NanoCpus}} memory bytes {{.HostConfig.Memory}}' "$id"
docker exec "$id" sh -c 'for file in cpu.max memory.max memory.swap.max; do echo "$file $(cat /sys/fs/cgroup/$file)"; done'
for i in {1..60}; do
  if curl -fs "$TEST_URL/health/" >/dev/null; then break; fi
  sleep 1
done
echo "Health $(curl -fsS "$TEST_URL/health/")"
cd web
node login-test.mjs
node load.mjs
docker exec "$id" sh -c 'echo "Peak bytes after load $(cat /sys/fs/cgroup/memory.peak)"'
node donation-ui.cjs
node browser.cjs
node foodassist.cjs
node messenger.cjs
docker exec "$id" sh -c 'echo "Peak bytes overall $(cat /sys/fs/cgroup/memory.peak)"; cat /sys/fs/cgroup/memory.events'
echo "Health after tests $(curl -fsS "$TEST_URL/health/")"
