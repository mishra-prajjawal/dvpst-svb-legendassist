#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

[[ ${GITHUB_REF:-} == refs/heads/main && ${GITHUB_EVENT_NAME:-} == workflow_dispatch &&
   ${GITHUB_SHA:-} =~ ^[0-9a-f]{40}$ && ${RELEASE_CANDIDATE:-} == "$GITHUB_SHA" &&
   ${APPROVED_EXAMPLE_SHA:-} == "$GITHUB_SHA" ]] || {
    echo 'Example deployment requires dispatch of the approved SHA on main.' >&2
    exit 2
}
: "${VERCEL_ORG_ID:?}" "${VERCEL_PROJECT_ID:?}" "${VERCEL_TOKEN:?}"
: "${VERCEL_AUTOMATION_BYPASS_SECRET:?}" "${PRODUCTION_WEB_ORIGIN:?}"
[[ $PRODUCTION_WEB_ORIGIN =~ ^https://[a-zA-Z0-9.-]+$ && $VERCEL_AUTOMATION_BYPASS_SECRET =~ ^[A-Za-z0-9_-]+$ ]]

umask 077
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
printf 'x-vercel-protection-bypass: %s\n' "$VERCEL_AUTOMATION_BYPASS_SECRET" > "$scratch/auth"

vercel_id() {
    vercel inspect "$1" --json --token="$VERCEL_TOKEN" |
        jq -er '.id | select(type == "string" and startswith("dpl_"))'
}

smoke() {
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

python3 scripts/build-example-release.py "$scratch/deploy"
jq -n --arg org "$VERCEL_ORG_ID" --arg project "$VERCEL_PROJECT_ID" \
    '{orgId: $org, projectId: $project}' > "$scratch/deploy/.vercel/project.json"
cd "$scratch/deploy"
origin=$(vercel deploy --prebuilt --prod --skip-domain --token="$VERCEL_TOKEN" --meta "credeviaSha=$GITHUB_SHA")
[[ $origin =~ ^https://[a-zA-Z0-9.-]+\.vercel\.app$ && $origin != "$PRODUCTION_WEB_ORIGIN" ]] || {
    echo 'Invalid generated Vercel URL.' >&2; exit 1;
}
for path in / /example /privacy; do
    status=$(curl -sS --max-time 8 -o /dev/null -w '%{http_code}' "$origin$path")
    [[ $status == 401 || $status == 403 || $status == 302 || $status == 307 ]] || {
        echo 'The Vercel candidate is publicly accessible.' >&2; exit 1;
    }
done
candidate_id=$(vercel_id "$origin")
smoke "$origin" -H "@$scratch/auth"
vercel promote "$origin" --yes --token="$VERCEL_TOKEN"
[[ $(vercel_id "$PRODUCTION_WEB_ORIGIN") == "$candidate_id" ]]
smoke "$PRODUCTION_WEB_ORIGIN"
printf 'Example candidate %s is served by Vercel deployment %s\n' "$GITHUB_SHA" "$candidate_id"
