#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

[[ ${GITHUB_REF:-} == refs/heads/main ]] || { echo 'Deployments require main.' >&2; exit 2; }
release_mode=${1:-}
case $release_mode in
    staging)
        environment=staging
        vercel_environment=preview
        web_origin_expected=${STAGING_WEB_ORIGIN:?}
        ;;
    production|example)
        approved_sha=${APPROVED_RELEASE_SHA:-}
        if [[ $release_mode == example ]]; then approved_sha=${APPROVED_EXAMPLE_SHA:-}; fi
        [[ ${GITHUB_EVENT_NAME:-} == workflow_dispatch && ${RELEASE_CANDIDATE:-} == "${GITHUB_SHA:?}" \
           && $approved_sha == "$GITHUB_SHA" ]] || {
            echo 'Production requires dispatch of the approved candidate SHA.' >&2; exit 2;
        }
        environment=production
        vercel_environment=production
        web_origin_expected=${PRODUCTION_WEB_ORIGIN:?}
        ;;
    *) exit 2 ;;
esac
: "${VERCEL_ORG_ID:?}" "${VERCEL_PROJECT_ID:?}" "${VERCEL_TOKEN:?}"
: "${VERCEL_AUTOMATION_BYPASS_SECRET:?}" "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}"
[[ $web_origin_expected =~ ^https://[a-zA-Z0-9.-]+$ ]] || { echo 'Invalid web HTTPS origin' >&2; exit 1; }
[[ $GITHUB_SHA =~ ^[0-9a-f]{40}$ && $GITHUB_RUN_ID =~ ^[0-9]+$ ]]
[[ $VERCEL_AUTOMATION_BYPASS_SECRET =~ ^[A-Za-z0-9_-]+$ ]]

umask 077
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT

protected() {
    local status
    status=$(curl -sS --max-time 8 -o /dev/null -w '%{http_code}' "$1/example")
    [[ $status == 401 || $status == 403 || $status == 302 || $status == 307 ]]
}

vercel_id() {
    vercel inspect "$1" --json --token="$VERCEL_TOKEN" |
        jq -er '.id | select(type == "string" and startswith("dpl_"))'
}

guarded_candidate() {
    [[ $1 =~ ^https://[a-zA-Z0-9.-]+\.vercel\.app$ && $1 != "$web_origin_expected" ]] || {
        echo 'Invalid generated Vercel deployment URL.' >&2; return 1;
    }
    protected "$1" || { echo 'Vercel deployment is not protected.' >&2; return 1; }
    vercel_id "$1"
}

smoke_static() {
    local origin=$1 path status
    shift
    for path in / /example /privacy; do
        status=$(curl -sS --max-time 8 "$@" -D "$scratch/headers" -o "$scratch/body" -w '%{http_code}' "$origin$path")
        [[ $status == 200 ]]
        grep -Ei "^content-security-policy:.*script-src 'none'" "$scratch/headers" >/dev/null
        if [[ $path == /privacy ]]; then
            grep -Fq '<h1>Example site privacy</h1>' "$scratch/body"
        else
            grep -Fq 'The live checker is unavailable.' "$scratch/body"
        fi
    done
    for path in /plan /api/v1/institutions; do
        [[ $(curl -sS --max-time 8 "$@" -o /dev/null -w '%{http_code}' "$origin$path") == 404 ]]
    done
}

printf 'x-vercel-protection-bypass: %s\n' "$VERCEL_AUTOMATION_BYPASS_SECRET" > "$scratch/auth"
if [[ $release_mode == example ]]; then
    python3 scripts/build-example-release.py "$scratch/deploy"
    jq -n --arg org "$VERCEL_ORG_ID" --arg project "$VERCEL_PROJECT_ID" \
        '{orgId: $org, projectId: $project}' > "$scratch/deploy/.vercel/project.json"
    cd "$scratch/deploy"
    web_origin=$(vercel deploy --prebuilt --prod --skip-domain --token="$VERCEL_TOKEN" --meta "credeviaSha=$GITHUB_SHA")
    candidate_id=$(guarded_candidate "$web_origin")
    smoke_static "$web_origin" -H "@$scratch/auth"
    vercel promote "$web_origin" --yes --token="$VERCEL_TOKEN"
    [[ $(vercel_id "$web_origin_expected") == "$candidate_id" ]]
    smoke_static "$web_origin_expected"
    printf 'Example candidate %s is served by Vercel deployment %s\n' "$GITHUB_SHA" "$candidate_id"
    exit
fi

for file in apps/api/Dockerfile apps/web/package.json apps/web/package-lock.json; do
    [[ -f $file ]] || { echo "Deployable target missing: $file" >&2; exit 1; }
done
: "${RAILWAY_PROJECT_ID:?}" "${RAILWAY_SERVICE:?}" "${RAILWAY_TOKEN:?}" "${API_ORIGIN:?}"
[[ $API_ORIGIN =~ ^https://[a-zA-Z0-9.-]+$ && $API_ORIGIN != "$web_origin_expected" ]] || {
    echo 'Invalid or overlapping API HTTPS origin.' >&2; exit 1;
}
railway_target=(--project "$RAILWAY_PROJECT_ID" --environment "$environment" --service "$RAILWAY_SERVICE")
railway deployment list "${railway_target[@]}" --limit 10 --json > "$scratch/prior"
railway up apps/api --path-as-root --ci "${railway_target[@]}" --message "$GITHUB_SHA/$GITHUB_RUN_ID"
railway deployment list "${railway_target[@]}" --limit 10 --json > "$scratch/current"
deployment=$(jq -ers '.[0] as $old | [.[1][] | select(.id as $id | all($old[]; .id != $id))] |
    if length == 1 then .[0].id else error("Unable to identify exactly one new deployment") end' "$scratch/prior" "$scratch/current")
[[ $deployment =~ ^[0-9a-f-]{36}$ ]]
ready=false
for ((attempt=0; attempt<24; attempt++)); do
    if status=$(curl -fsS --max-time 5 -D "$scratch/headers" -o /dev/null -w '%{http_code}' "$API_ORIGIN/health/ready") &&
        [[ $status == 200 ]] &&
        tr -d '\r' < "$scratch/headers" | grep -Fxi "X-Credevia-Deployment: $deployment" >/dev/null; then
        ready=true
        break
    fi
    sleep 5
done
[[ $ready == true ]] || { echo 'Candidate API did not become ready.' >&2; exit 1; }
printf 'Candidate %s served by Railway deployment %s\n' "$GITHUB_SHA" "$deployment"

cd apps/web
pulled_env="$PWD/.vercel/.env.$vercel_environment.local"
if [[ -f $pulled_env ]]; then cp -p -- "$pulled_env" "$scratch/original-env"; fi
restore_env() {
    if [[ -f $scratch/original-env ]]; then
        mv -- "$scratch/original-env" "$pulled_env"
    else
        rm -f -- "$pulled_env"
    fi
    rm -rf -- "$scratch"
}
trap restore_env EXIT
vercel pull --yes --environment="$vercel_environment" --token="$VERCEL_TOKEN"
build_flags=()
deploy_flags=()
if [[ $environment == production ]]; then
    build_flags+=(--prod)
    deploy_flags+=(--prod --skip-domain)
fi
# Bind the public URL to the verified API candidate.
NEXT_PUBLIC_API_BASE_URL="$API_ORIGIN" vercel build "${build_flags[@]}" --token="$VERCEL_TOKEN"
web_origin=$(vercel deploy --prebuilt "${deploy_flags[@]}" --token="$VERCEL_TOKEN" --meta "credeviaSha=$GITHUB_SHA")
candidate_id=$(guarded_candidate "$web_origin")
if [[ $environment == production ]]; then
    for path in example privacy; do
        [[ $(curl -fsS --max-time 8 -H "@$scratch/auth" -o /dev/null -w '%{http_code}' "$web_origin/$path") == 200 ]]
    done
    vercel promote "$web_origin" --yes --token="$VERCEL_TOKEN"
else
    vercel alias set "$web_origin" "${web_origin_expected#https://}" --token="$VERCEL_TOKEN"
    protected "$web_origin_expected" || { echo 'Staging alias is not protected.' >&2; exit 1; }
fi
[[ $(vercel_id "$web_origin_expected") == "$candidate_id" ]] ||
    { echo 'The serving domain does not resolve to the candidate deployment.' >&2; exit 1; }
[[ $(curl -fsS --max-time 8 -H "@$scratch/auth" -o /dev/null -w '%{http_code}' "$web_origin_expected/example") == 200 ]]
printf 'Candidate %s is served by Vercel deployment %s (%s)\n' "$GITHUB_SHA" "$candidate_id" "$web_origin"
