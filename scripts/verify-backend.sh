#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
umask 077
if [[ ${VERIFY_LIVE_PREVIEW:-} == 1 ]]; then
    [[ ${VERIFY_WEB:-} == 1 && ${VERIFY_PREVIEW:-} == 1 && ${VERIFY_MODAL_PREVIEW:-} == 1 &&
       ${VERIFY_STAGE_PROVIDERS:-} != 1 && ${VERIFY_PUBLIC_POLICY_PILOT:-} != 1 ]] || {
        echo 'Live preview requires an isolated Modal web preview.' >&2
        exit 2
    }
fi
if [[ -n ${VERIFY_RELEASE_LABELS:-} || -n ${VERIFY_RELEASE_CORPUS:-} ]]; then
    [[ -f ${VERIFY_RELEASE_LABELS:-} && -f ${VERIFY_RELEASE_CORPUS:-} ]] || {
        echo 'Supply both the held-out labels and the reviewed corpus SQL for release evaluation.' >&2
        exit 2
    }
fi
if [[ ${VERIFY_STAGE_PROVIDERS:-} == 1 ]]; then
    set +x
    [[ -f stage.env && ${VERIFY_PROVIDER_CASES:-} != 1 && ${VERIFY_MODAL_PREVIEW:-} != 1 ]] || {
        echo 'Live provider verification requires an ignored local stage.env and an isolated provider case.' >&2
        exit 2
    }
    declare -A stage_values=()
    while IFS='=' read -r name value || [[ -n $name ]]; do
        case "$name" in
            EXA_API_KEY|OPENAI_API_KEY|OPENAI_MODEL|OPENAI_STAGE_RPM|OPENAI_STAGE_TPM)
                if [[ ${stage_values[$name]+set} || ! $value =~ ^[[:graph:]]+$ ]]; then
                    printf 'Invalid or duplicate stage setting %s.\n' "$name" >&2
                    exit 2
                fi
                stage_values[$name]=$value ;;
        esac
    done < stage.env
    stage_names=(EXA_API_KEY OPENAI_API_KEY OPENAI_MODEL OPENAI_STAGE_RPM OPENAI_STAGE_TPM)
    for name in "${stage_names[@]}"; do
        [[ ${stage_values[$name]+set} ]] || { printf 'Missing stage setting %s.\n' "$name" >&2; exit 2; }
    done
    if [[ ${stage_values[OPENAI_MODEL]} != gpt-6-luna || ! ${stage_values[OPENAI_STAGE_RPM]} =~ ^[1-9][0-9]{0,6}$ \
       || ! ${stage_values[OPENAI_STAGE_TPM]} =~ ^[1-9][0-9]{0,8}$ ]] ||
       ((stage_values[OPENAI_STAGE_RPM] > 1000000 || stage_values[OPENAI_STAGE_TPM] > 100000000)); then
        echo 'Use gpt-6-luna and valid positive OpenAI project RPM and TPM in stage.env.' >&2
        exit 2
    fi
fi
temp=$(mktemp -d)
export VERIFY_PG_FILE="$temp/postgres"
export VERIFY_API_FILE="$temp/api"
openssl rand -hex 32 > "$VERIFY_PG_FILE"
openssl rand -hex 32 > "$VERIFY_API_FILE"
chmod 0444 "$VERIFY_PG_FILE" "$VERIFY_API_FILE"
project="credevia-backend-${temp##*.}"
compose=(docker compose --env-file /dev/null -f compose.yaml -f compose.backend.yaml -p "${project,,}")
if [[ ${VERIFY_WEB:-} == 1 || ${VERIFY_QUALIFY:-} == 1 ]]; then
    compose+=(-f compose.web.yaml)
fi
if [[ ${VERIFY_LIVE_PREVIEW:-} == 1 ]]; then compose+=(-f scripts/compose-live-preview.yaml); fi
if [[ -n ${VERIFY_DB_DISK:-} ]]; then
    compose+=(-f scripts/compose-quota.yaml)
fi
cleanup() {
    status=$?
    if ((status)); then "${compose[@]}" logs --tail 25 api db >&2 || true; fi
    "${compose[@]}" down -v --remove-orphans --rmi local >/dev/null || true
    if [[ -n ${gateway_pid:-} ]]; then
        kill "$gateway_pid" 2>/dev/null || true
        wait "$gateway_pid" 2>/dev/null || true
    fi
    rm -rf -- "$temp/gateway"
    rm -f -- "$VERIFY_PG_FILE" "$VERIFY_API_FILE" "$temp"/budget-* "$temp/provider-evaluation"
    rmdir -- "$temp"
    exit "$status"
}
trap cleanup EXIT
trap "exit 130" INT
trap "exit 143" TERM
"${compose[@]}" build api
if [[ ${VERIFY_WEB:-} == 1 ]]; then "${compose[@]}" build web; fi
"${compose[@]}" up -d --wait --wait-timeout 120 db
pg() { "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d credevia "$@"; }
migrations=(apps/api/migrations/*.sql)
if [[ ${VERIFY_LIVE_PREVIEW:-} == 1 ]]; then
    for migration in "${migrations[@]}"; do pg < "$migration"; done
    pg < data/pilot-registry.sql
    python3 scripts/corpus-pilot.py sql | pg
    pg < data/preview-registry.sql
    pg < data/pilot-reviews.sql
    pg <<'SQL'
DELETE FROM credevia.policy_targets t USING credevia.institutions i
WHERE i.id=t.institution_id AND NOT t.discover_by_host AND NOT (t.stage='FINAL_DOCUMENTS' AND (
    (t.role='issuer' AND i.ror_id='https://ror.org/052gg0110') OR
    (t.role='recipient' AND i.ror_id='https://ror.org/006hf6230')));
SQL
else
    # Cover an existing Leg 1 database and a fresh database through the same migration sequence.
    pg < apps/api/migrations/001_foundation.sql
    pg < apps/api/tests/leg1-data.sql
    pg < apps/api/migrations/002_resolution.sql
    pg < apps/api/migrations/002_resolution.sql
    pg < apps/api/tests/upgrade.sql
    pg < apps/api/migrations/003_journey.sql
    pg < apps/api/migrations/003_journey.sql
    for migration in "${migrations[@]:3}"; do
        pg < "$migration"
        pg < "$migration"
    done
    "${compose[@]}" exec -T db createdb -U postgres fresh
    for migration in "${migrations[@]}"; do
        "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d fresh < "$migration"
    done
    if [[ ${VERIFY_STAGING_SQL:-} == 1 ]]; then
        pg <<'SQL'
CREATE ROLE credevia_staging_migrator LOGIN;
CREATE ROLE credevia_staging_api LOGIN;
GRANT credevia_api TO credevia_staging_api;
GRANT credevia_migrate TO credevia_staging_migrator;
GRANT credevia_read TO credevia_staging_migrator WITH ADMIN OPTION;
CREATE DATABASE credevia_staging OWNER credevia_staging_migrator;
SQL
        stage_pg() {
            "${compose[@]}" exec -T db env 'PGOPTIONS=-c role=credevia_staging_migrator' \
                psql -Xq -v ON_ERROR_STOP=1 -U postgres -d credevia_staging "$@"
        }
        for run in 1 2; do
            for migration in apps/api/migrations/*.sql; do stage_pg < "$migration"; done
            stage_pg < scripts/staging-fixtures.sql
        done
        [[ $(stage_pg -Atc 'SELECT count(*) FROM credevia.policy_rules') == 2 ]]
        printf '%s\n' 'Restricted staging database migration and seed replay passed'
    fi
fi
pg -v "local_pass=$(< "$VERIFY_API_FILE")" <<'SQL'
CREATE ROLE credevia_local LOGIN PASSWORD :'local_pass';
GRANT credevia_api TO credevia_local;
SQL
password=${VERIFY_PREVIEW_PASSWORD:-$(openssl rand -hex 24)}
if [[ ${VERIFY_PREVIEW:-} == 1 ]]; then
    [[ -n ${VERIFY_PREVIEW_PASSWORD:-} ]]
fi
VERIFY_DEMO_HASH=$(printf '%s' "$password" | "${compose[@]}" run --no-deps -T --rm --entrypoint python api -c \
    'from app.main import HASHER; import sys; print(HASHER.hash(sys.stdin.read()))')
export VERIFY_DEMO_HASH
"${compose[@]}" up -d --wait --wait-timeout 120 api
if [[ ${VERIFY_LIVE_PREVIEW:-} != 1 ]]; then pg < apps/api/tests/seed.sql; fi
pilot_state=disabled
if [[ ${VERIFY_PUBLIC_POLICY_PILOT:-} == 1 ]]; then
    pg < data/public-policy-pilot.sql
    pg < data/pilot-registry.sql
    if [[ ${VERIFY_MODAL_PREVIEW:-} == 1 ]]; then
        python3 scripts/corpus-pilot.py sql | pg
        pg < data/preview-registry.sql
    fi
    pilot_state=$(pg -Atc "SELECT CASE WHEN min(v.fetched_at) >= now() - interval '24 hours'
        AND max(v.fetched_at) <= now() THEN 'fresh' ELSE 'stale' END
        FROM credevia.policy_rules p JOIN credevia.source_versions v ON p.source_version_id=v.id
        WHERE p.extraction_version='public-policy-pilot-1' HAVING count(*)=2")
    [[ -n $pilot_state ]]
fi
if [[ ${VERIFY_PROVIDER_CASES:-} == 1 || ${VERIFY_STAGE_PROVIDERS:-} == 1 ]]; then
    pg < data/pilot-registry.sql
    pg < data/pilot-reviews.sql
fi
api_id=$("${compose[@]}" ps -q api)
[[ $(docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}' "$api_id") == "${VERIFY_API_NANOCPUS:-550000000} ${VERIFY_API_MEMORY:-500000000}" ]]
if [[ -n ${UPDATE_OPENAPI:-} ]]; then
    "${compose[@]}" exec -T api python -c 'import json; from app.main import create_app; print(json.dumps(create_app().openapi(), indent=2, sort_keys=True))' > contracts/openapi.json
fi
"${compose[@]}" exec -T api python -c 'import json, sys; from app.main import create_app; assert create_app().openapi() == json.load(sys.stdin)' < contracts/openapi.json
if [[ ${VERIFY_LIVE_PREVIEW:-} != 1 ]]; then
    "${compose[@]}" exec -T api sh -c 'cat > /tmp/decisions.json' < data/fixtures/decisions.json
    "${compose[@]}" exec -T api python - < apps/api/tests/domain_test.py
    "${compose[@]}" exec -T api python - < apps/api/tests/reporting_test.py
    "${compose[@]}" exec -T api env "TEST_PASSWORD=$password" "TEST_ORIGIN=${VERIFY_WEB_ORIGIN:-http://localhost:$([[ ${VERIFY_WEB:-} == 1 || ${VERIFY_QUALIFY:-} == 1 ]] && echo 13000 || echo 3000)}" \
        "TEST_PUBLIC_POLICY_PILOT=$pilot_state" python - < apps/api/tests/http_test.py
    if [[ ${VERIFY_API_TIMING:-} == 1 ]]; then
        test_origin=http://localhost:3000
        if [[ ${VERIFY_WEB:-} == 1 || ${VERIFY_QUALIFY:-} == 1 ]]; then
            test_origin=http://localhost:13000
        fi
        "${compose[@]}" exec -T api env TEST_PASSWORD="$password" TEST_ORIGIN="$test_origin" \
            python - < apps/api/tests/timing_test.py
    fi
fi
if [[ ${VERIFY_WEB:-} == 1 ]]; then
    "${compose[@]}" up -d --wait --wait-timeout 120 web
    web_id=$("${compose[@]}" ps -q web)
    [[ $(docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}}' "$web_id") == '150000000 402653184' ]]
    if [[ ${VERIFY_PREVIEW:-} == 1 ]]; then
        mkdir "$temp/gateway"
        if [[ ${VERIFY_MODAL_PREVIEW:-} == 1 ]]; then
            sed 's/listen 127.0.0.1:8080;/listen 8080;/' scripts/modal-preview.conf > "$temp/gateway/nginx.conf"
        else
            cp scripts/modal-preview.conf "$temp/gateway/nginx.conf"
        fi
        (cd "$temp/gateway" && exec nginx -p "$PWD/" -c nginx.conf -g 'daemon off;') &
        gateway_pid=$!
        curl --retry 8 --retry-connrefused --retry-delay 1 -fsS http://localhost:8080/example >/dev/null
        if [[ ${VERIFY_LIVE_PREVIEW:-} == 1 ]]; then
            python3 scripts/live-preview-case.py > "$temp/provider-evaluation"
            pg -Atc "SELECT json_build_object('provider_reservations',json_agg(summary)) FROM (
                SELECT request_kind,count(*) AS calls,sum(confirmed_microusd) AS confirmed_microusd,
                    sum(reserved_microusd) FILTER (WHERE confirmed_microusd IS NULL) AS held_microusd,
                    sum(input_tokens) AS input_tokens,sum(output_tokens) AS output_tokens,service_tier
                FROM credevia.provider_reservations WHERE request_kind IS NOT NULL GROUP BY request_kind,service_tier
            ) summary" >> "$temp/provider-evaluation"
            pg -c 'UPDATE credevia.provider_budget SET halted=true'
            mv -- "$temp/provider-evaluation" /tmp/credevia-live-case.jsonl
        else
            curl -fsS 'http://localhost:8080/api/v1/institutions?q=Synthetic' | grep 'Synthetic Issuer' >/dev/null
        fi
        printf '%s\n' 'Preview ready on port 8080'
        python3 scripts/preview-idle.py "$temp/gateway/preview-activity.sock" 900
        printf '%s\n' 'Preview idle for 15 minutes'
        exit
    fi
    if [[ ${VERIFY_BROWSER_CONTAINER:-} == 1 ]]; then
        export TEST_DEMO_PASSWORD="$password"
        docker run --rm --network host -e TEST_DEMO_PASSWORD credevia-modal-browser npm test
        unset TEST_DEMO_PASSWORD
    else
        (cd apps/web && TEST_DEMO_PASSWORD="$password" npm test)
    fi
    if [[ ${VERIFY_LIGHTHOUSE:-} == 1 ]]; then
        docker run --rm --network host --ipc=host credevia-modal-browser sh -ec '
            export CHROME_PATH=$(find /ms-playwright -path "*/chrome-linux64/chrome" | head -n 1)
            export LIGHTHOUSE_CHROME_FLAGS="--headless --no-sandbox"
            bash /workspace/scripts/verify-lighthouse.sh' || browser_status=$?
    fi
    printf 'Web memory peak in bytes: '
    "${compose[@]}" exec -T web cat /sys/fs/cgroup/memory.peak
    if [[ ${VERIFY_LOAD:-} == 1 ]]; then
        pg <<'SQL'
INSERT INTO credevia.institutions(id,display_name,country,city,registry_version)
SELECT gen_random_uuid(),'Benchmark institution ' || lpad(i::text,4,'0'),'GB','Synthetic',1
FROM generate_series(1,1000) AS i;
ANALYZE credevia.institutions;
EXPLAIN (ANALYZE, BUFFERS)
SELECT id,display_name,country,city FROM credevia.institutions
WHERE active AND lower(display_name) LIKE 'benchmark institution 07%'
ORDER BY (lower(display_name)='benchmark institution 07') DESC,lower(display_name),id LIMIT 10;
SQL
        TEST_DEMO_PASSWORD="$password" python3 scripts/journey-load.py --requests 30 --write-percent 10
        TEST_DEMO_PASSWORD="$password" python3 scripts/journey-load.py --requests 30 --write-percent 30
        TEST_DEMO_PASSWORD="$password" python3 scripts/journey-load.py --requests 60 --workers 12 --write-percent 30
        "${compose[@]}" exec -T api cat /sys/fs/cgroup/cpu.stat
    fi
fi
qualification_status=0
if [[ ${VERIFY_QUALIFY:-} == 1 ]]; then
    pg -c 'TRUNCATE credevia.admission'
    pg < apps/api/tests/benchmark.sql
    load_flags=(--qualification)
    if [[ ${VERIFY_QUALIFY_SUSTAINED:-} == 1 ]]; then load_flags+=(--sustained); fi
    python3 scripts/journey-load.py "${load_flags[@]}" || qualification_status=$?
    pg <<'SQL'
SELECT terminal.kind, count(*) AS jobs,
       round((1000 * percentile_cont(0.99) WITHIN GROUP
          (ORDER BY extract(epoch FROM terminal.created_at - accepted.created_at)))::numeric, 2) AS p99_ms
FROM credevia.job_events accepted
JOIN credevia.job_events terminal USING (job_id)
WHERE accepted.seq=1 AND terminal.seq=2
GROUP BY terminal.kind;
SQL
    "${compose[@]}" exec -T api cat /sys/fs/cgroup/cpu.stat
fi
printf "API memory peak in bytes: "
"${compose[@]}" exec -T api cat /sys/fs/cgroup/memory.peak
"${compose[@]}" stop api
if [[ ${VERIFY_QUALIFY:-} == 1 && ( ${VERIFY_PROVIDER_CASES:-} == 1 || ${VERIFY_STAGE_PROVIDERS:-} == 1 ) ]]; then
    # The overload phase intentionally fills the synthetic admission windows.
    pg -c 'TRUNCATE credevia.admission'
fi
if [[ ${VERIFY_PROVIDER_CASES:-} == 1 ]]; then
    "${compose[@]}" run --no-deps -T --rm -e "TEST_PASSWORD=$password" --entrypoint sh api -c \
        'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -' \
        < apps/api/tests/provider_cases.py | tee "$temp/provider-evaluation"
    [[ $(pg -Atc "SELECT count(*) FROM credevia.provider_reservations WHERE request_kind IS NOT NULL") == 15 ]]
    python3 scripts/policy-evaluation.py data/fixtures/pilot-evaluation.json "$temp/provider-evaluation"
    pg < apps/api/tests/discovery.sql
    "${compose[@]}" run --no-deps -T --rm -e "TEST_PASSWORD=$password" --entrypoint sh api -c \
        'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -' < apps/api/tests/discovery_test.py
    [[ $(pg -Atc "SELECT count(*) FROM credevia.provider_reservations WHERE request_kind IS NOT NULL") == 27 ]]
fi
if [[ ${VERIFY_STAGE_PROVIDERS:-} == 1 ]]; then
    live_usage() {
        pg -c "SELECT request_kind, count(*) AS calls, sum(confirmed_microusd) AS confirmed_microusd,
            sum(reserved_microusd) FILTER (WHERE confirmed_microusd IS NULL) AS unresolved_microusd,
            sum(input_tokens) AS input_tokens, sum(output_tokens) AS output_tokens, service_tier
            FROM credevia.provider_reservations WHERE request_kind IS NOT NULL GROUP BY request_kind,service_tier"
    }
    live_status=0
    (
        for name in "${stage_names[@]}"; do export "$name=${stage_values[$name]}"; done
        "${compose[@]}" run --no-deps -T --rm -e "TEST_PASSWORD=$password" \
            -e VERIFY_STAGE_PROVIDERS=1 -e PROVIDER_LIVE_ENABLED=1 -e EXA_API_KEY -e OPENAI_API_KEY -e OPENAI_MODEL \
            -e OPENAI_STAGE_RPM -e OPENAI_STAGE_TPM -e PROVIDER_PRICE_VERSION=2026-12-08 -e PROVIDER_SPEND_LIMIT_MICROUSD=500000 \
            --entrypoint sh api -c 'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -' \
            < apps/api/tests/provider_cases.py | tee "$temp/provider-evaluation"
    ) || live_status=$?
    live_usage
    pg -c "SELECT i.display_name,r.role,r.stage,count(*) AS approved, count(v.rule_id) AS verified
        FROM credevia.policy_reviews r JOIN credevia.institutions i ON i.id=r.institution_id
        LEFT JOIN credevia.policy_verifications v ON v.rule_id=r.id
        WHERE r.active GROUP BY i.display_name,r.role,r.stage ORDER BY i.display_name,r.role,r.stage"
    ((live_status == 0)) || exit "$live_status"
    python3 scripts/policy-evaluation.py data/fixtures/pilot-evaluation.json "$temp/provider-evaluation"
fi
if [[ ${VERIFY_WEB:-} == 1 && ( ${VERIFY_PROVIDER_CASES:-} == 1 || ${VERIFY_STAGE_PROVIDERS:-} == 1 ) ]]; then
    "${compose[@]}" up -d --wait --wait-timeout 30 api
    if [[ ${VERIFY_BROWSER_CONTAINER:-} == 1 ]]; then
        TEST_DEMO_PASSWORD="$password" docker run --rm --network host -e TEST_DEMO_PASSWORD -e TEST_PROVIDER_CASES=1 \
            credevia-modal-browser npm test -- --grep 'public-policy clarification'
    else
        (cd apps/web && TEST_DEMO_PASSWORD="$password" TEST_PROVIDER_CASES=1 npm test -- --grep 'public-policy clarification')
    fi
    "${compose[@]}" stop api
fi
if [[ ${VERIFY_RECOVERY:-} == 1 ]]; then
    recovery_job=00000000-0000-0000-0000-000000000092
    pg < apps/api/tests/recovery.sql
    status=0
    "${compose[@]}" run --no-deps -T --rm --entrypoint sh api -c \
        'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -' \
        < apps/api/tests/crash_claim.py || status=$?
    [[ $status == 97 ]]
    "${compose[@]}" up -d --wait --wait-timeout 30 api
    for ((attempt=0; attempt<35; attempt++)); do
        recovered=$(pg -Atc "SELECT state FROM credevia.resolution_jobs WHERE id='$recovery_job'")
        if [[ $recovered == COMPLETED ]]; then break; fi
        sleep 1
    done
    [[ $recovered == COMPLETED ]]
    [[ $(pg -Atc "SELECT count(*) FROM credevia.job_events WHERE job_id='$recovery_job' AND seq=2 AND kind='completed'") == 1 ]]
    "${compose[@]}" stop api
    pg -c "INSERT INTO credevia.plan_shares(view_digest,management_digest,owner_id,job_id,retry_digest,include_status,payload,expires_at)
        SELECT sha256('synthetic view'::bytea),sha256('synthetic management'::bytea),owner_id,job_id,'\x01',false,payload,
        clock_timestamp()+interval '1 hour' FROM credevia.plans JOIN credevia.resolution_jobs ON id=job_id WHERE job_id='$recovery_job'"
    "${compose[@]}" exec -T db createdb -U postgres restored
    "${compose[@]}" exec -T db pg_dump -U postgres credevia |
        "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d restored
    pg -c "DELETE FROM credevia.plan_shares WHERE job_id='$recovery_job'; DELETE FROM credevia.resolution_jobs WHERE id='$recovery_job'"
    restored() { "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d restored "$@"; }
    [[ $(restored -Atc "SELECT count(*) FROM credevia.plan_shares WHERE job_id='$recovery_job'") == 1 ]]
    restored < apps/api/tests/purge-restored-private.sql
    [[ $(restored -Atc 'SELECT (SELECT count(*) FROM credevia.plans)+(SELECT count(*) FROM credevia.plan_shares)+(SELECT count(*) FROM credevia.demo_sessions)') == 0 ]]
    [[ $(restored -Atc 'SELECT count(*)>0 FROM credevia.policy_rules') == t ]]
    printf '%s\n' 'Worker crash recovery and isolated backup purge passed'
    if [[ ${VERIFY_WEB:-} == 1 ]]; then
        "${compose[@]}" stop db
        curl -fsS http://localhost:13000/example >/dev/null
        "${compose[@]}" up -d --wait --wait-timeout 60 db
        printf '%s\n' 'Static example served with API and PostgreSQL stopped'
    fi
fi
race_pg() { "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d fresh "$@"; }
if [[ ${VERIFY_PROVIDER_CASES:-} == 1 ]]; then
    race_pg < data/pilot-registry.sql
    race_pg < data/pilot-reviews.sql
    race_pg < apps/api/tests/provider_fences.sql
fi
race_pg < apps/api/tests/races.sql

race_pg -c 'TRUNCATE credevia.provider_reservations'
pids=()
for n in 1 2 3 4 5; do
    race_pg -At -c "SELECT credevia.reserve_provider(gen_random_uuid(),1500000,'synthetic-race')" > "$temp/budget-$n" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
[[ $(grep -Ehxc "[tf]" "$temp"/budget-* | awk '{ sum += $1 } END { print sum }') == 5 ]]
[[ $(grep -hxc t "$temp"/budget-* | awk '{ sum += $1 } END { print sum }') == 1 ]]
rm -f -- "$temp"/budget-*
printf '%s\n' 'Lease fencing and concurrent provider budget checks passed'

if [[ ${VERIFY_CORPUS_PILOT:-} == 1 ]]; then
    python3 scripts/corpus-pilot.py sql | race_pg
    python3 scripts/corpus-pilot.py sql | race_pg
    pg -v "local_pass=$(< "$VERIFY_API_FILE")" <<'SQL'
CREATE ROLE credevia_corpus_test LOGIN PASSWORD :'local_pass';
GRANT credevia_ingest TO credevia_corpus_test;
SQL
    "${compose[@]}" run --no-deps -T --rm -e PGHOST=db -e PGDATABASE=fresh -e PGUSER=credevia_corpus_test \
        --entrypoint sh api -c 'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -' \
        < apps/api/tests/corpus_pilot.py
fi

if [[ -n ${VERIFY_RELEASE_LABELS:-} ]]; then
    "${compose[@]}" exec -T db createdb -U postgres policy_eval
    evaluation_pg() { "${compose[@]}" exec -T db psql -Xq -v ON_ERROR_STOP=1 -U postgres -d policy_eval; }
    for migration in "${migrations[@]}"; do evaluation_pg < "$migration"; done
    evaluation_pg < "$VERIFY_RELEASE_CORPUS"
    "${compose[@]}" run --no-deps -T --rm -e DATABASE_URL=postgresql://credevia_local@db/policy_eval \
        -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=3000' \
        --entrypoint sh api -c 'export PGPASSWORD="$(cat /run/secrets/verify_api)"; exec python -c "$1"' \
        sh "$(< apps/api/tests/release_cases.py)" < "$VERIFY_RELEASE_LABELS" | tee "$temp/provider-evaluation"
    python3 scripts/policy-evaluation.py "$VERIFY_RELEASE_LABELS" "$temp/provider-evaluation" --release
fi

exit "$((qualification_status || ${browser_status:-0}))"
