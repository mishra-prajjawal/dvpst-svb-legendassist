#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

[[ ${1:-} == staging && ${GITHUB_REF:-} == refs/heads/main ]] || {
    echo 'This rehearsal runs only against staging from main.' >&2; exit 2;
}
for file in apps/api/Dockerfile apps/web/package.json apps/web/package-lock.json; do
    [[ -f $file ]] || { echo "Deployable target missing: $file" >&2; exit 1; }
done
: "${RAILWAY_PROJECT_ID:?}" "${RAILWAY_SERVICE:?}" "${RAILWAY_TOKEN:?}" "${API_ORIGIN:?}"
: "${VERCEL_ORG_ID:?}" "${VERCEL_PROJECT_ID:?}" "${VERCEL_TOKEN:?}" "${STAGING_WEB_ORIGIN:?}"
: "${VERCEL_AUTOMATION_BYPASS_SECRET:?}" "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}"
for origin in "$API_ORIGIN" "$STAGING_WEB_ORIGIN"; do
    [[ $origin =~ ^https://[a-zA-Z0-9.-]+$ ]] || { echo 'Invalid staging HTTPS origin' >&2; exit 1; }
done
[[ $GITHUB_SHA =~ ^[0-9a-f]{40}$ && $GITHUB_RUN_ID =~ ^[0-9]+$ ]]
[[ $API_ORIGIN != "$STAGING_WEB_ORIGIN" && $VERCEL_AUTOMATION_BYPASS_SECRET =~ ^[A-Za-z0-9_-]+$ ]]

umask 077
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch" "$PWD/apps/web/.vercel/.env.preview.local"' EXIT
railway_target=(--project "$RAILWAY_PROJECT_ID" --environment staging --service "$RAILWAY_SERVICE")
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
trap 'rm -rf -- "$scratch" "$PWD/.vercel/.env.preview.local"' EXIT
vercel pull --yes --environment=preview --token="$VERCEL_TOKEN"
# Bind the public API URL to this stage even if the project's preview settings drift.
NEXT_PUBLIC_API_BASE_URL="$API_ORIGIN" vercel build --token="$VERCEL_TOKEN"
web_origin=$(vercel deploy --prebuilt --token="$VERCEL_TOKEN" --meta "credeviaSha=$GITHUB_SHA")
[[ $web_origin =~ ^https://[a-zA-Z0-9.-]+\.vercel\.app$ ]] || { echo 'Invalid Vercel deployment URL' >&2; exit 1; }
protected() {
    local status
    status=$(curl -sS --max-time 8 -o /dev/null -w '%{http_code}' "$1/example")
    [[ $status == 401 || $status == 403 || $status == 302 || $status == 307 ]]
}
vercel_id() {
    vercel inspect "$1" --json --token="$VERCEL_TOKEN" |
        jq -er '.id | select(type == "string" and startswith("dpl_"))'
}
candidate_id=$(vercel_id "$web_origin")
protected "$web_origin" || { echo 'Vercel deployment is not protected.' >&2; exit 1; }
vercel alias set "$web_origin" "${STAGING_WEB_ORIGIN#https://}" --token="$VERCEL_TOKEN"
[[ $(vercel_id "$STAGING_WEB_ORIGIN") == "$candidate_id" ]] ||
    { echo 'Staging alias does not resolve to the candidate deployment.' >&2; exit 1; }
protected "$STAGING_WEB_ORIGIN" || { echo 'Staging alias is not protected.' >&2; exit 1; }
printf 'x-vercel-protection-bypass: %s\n' "$VERCEL_AUTOMATION_BYPASS_SECRET" > "$scratch/auth"
[[ $(curl -fsS --max-time 8 -H "@$scratch/auth" -o /dev/null -w '%{http_code}' "$STAGING_WEB_ORIGIN/example") == 200 ]]
printf 'Candidate %s published to protected Vercel deployment %s (%s)\n' "$GITHUB_SHA" "$candidate_id" "$web_origin"
