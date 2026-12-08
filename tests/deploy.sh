#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp"/{bin,scripts,apps/{api,web}}
cp "$root/scripts/deploy.sh" "$temp/scripts/"
export PATH="$temp/bin:$PATH"
export TEST_LOG="$temp/commands" TEST_MARKER="$temp/new"
export RAILWAY_PROJECT_ID=synthetic RAILWAY_SERVICE=api RAILWAY_TOKEN=synthetic
export VERCEL_ORG_ID=synthetic VERCEL_PROJECT_ID=synthetic VERCEL_TOKEN=synthetic
export API_ORIGIN=https://api.invalid STAGING_WEB_ORIGIN=https://stage.invalid
export PRODUCTION_WEB_ORIGIN=https://production.invalid
export GITHUB_REF=refs/heads/main GITHUB_RUN_ID=1
export GITHUB_SHA=0123456789012345678901234567890123456789
export VERCEL_AUTOMATION_BYPASS_SECRET=synthetic
export FAKE_ID=00000000-0000-0000-0000-000000000001
for tool in railway vercel curl sleep; do
    cat > "$temp/bin/$tool" <<'STUB'
#!/usr/bin/env bash
set -eu
printf '%s %s\n' "${0##*/}" "$*" >> "$TEST_LOG"
if [[ ${0##*/} == railway && $1 == up ]]; then
    touch "$TEST_MARKER"
elif [[ ${0##*/} == railway && $1 == deployment ]]; then
    if [[ -e $TEST_MARKER ]]; then printf '[{"id":"%s"}]\n' "$FAKE_ID"; else echo '[]'; fi
elif [[ ${0##*/} == vercel && $1 == deploy ]]; then
    echo https://preview.vercel.app
elif [[ ${0##*/} == vercel && $1 == inspect ]]; then
    if [[ $2 == https://stage.invalid ]]; then
        printf '{"id":"%s"}\n' "${TEST_VERCEL_ID:-dpl_candidate}"
    else
        echo '{"id":"dpl_candidate"}'
    fi
elif [[ ${0##*/} == curl ]]; then
    case "${*: -1}" in
        */health/ready)
            while (( $# )); do
                if [[ $1 == -D ]]; then printf 'X-Credevia-Deployment: %s\r\n' "${TEST_READINESS_ID:-$FAKE_ID}" > "$2"; break; fi
                shift
            done
            echo 200 ;;
        *) if [[ " $* " == *' -H @'* ]]; then echo 200; else echo "${TEST_PREVIEW_STATUS:-401}"; fi ;;
    esac
fi
STUB
    chmod +x "$temp/bin/$tool"
done
if bash "$temp/scripts/deploy.sh" staging 2>/dev/null; then exit 1; fi
[[ ! -e $TEST_LOG ]]
touch "$temp/apps/api/Dockerfile" "$temp/apps/web/package.json" "$temp/apps/web/package-lock.json"
bash "$temp/scripts/deploy.sh" staging
grep -q '^railway up .*--environment staging' "$TEST_LOG"
grep -q '^vercel deploy --prebuilt .*--meta' "$TEST_LOG"
grep -q '^vercel alias set https://preview.vercel.app stage.invalid' "$TEST_LOG"

: > "$TEST_LOG"
rm -f "$TEST_MARKER"
if TEST_READINESS_ID=previous bash "$temp/scripts/deploy.sh" staging 2>/dev/null; then exit 1; fi
if grep -q '^vercel ' "$TEST_LOG"; then exit 1; fi

: > "$TEST_LOG"
rm -f "$TEST_MARKER"
if TEST_PREVIEW_STATUS=200 bash "$temp/scripts/deploy.sh" staging 2>/dev/null; then exit 1; fi
if grep -q '^vercel alias' "$TEST_LOG"; then exit 1; fi

: > "$TEST_LOG"
rm -f "$TEST_MARKER"
if TEST_VERCEL_ID=dpl_previous bash "$temp/scripts/deploy.sh" staging 2>/dev/null; then exit 1; fi
if grep -Eq '^curl .* -H .*stage.invalid' "$TEST_LOG"; then exit 1; fi

: > "$TEST_LOG"
if bash "$temp/scripts/deploy.sh" production 2>/dev/null; then exit 1; fi
if GITHUB_REF=refs/heads/other bash "$temp/scripts/deploy.sh" staging 2>/dev/null; then exit 1; fi
[[ ! -s $TEST_LOG ]]

export GITHUB_EVENT_NAME=workflow_dispatch RELEASE_CANDIDATE="$GITHUB_SHA"
if APPROVED_RELEASE_SHA=old bash "$temp/scripts/deploy.sh" production 2>/dev/null; then exit 1; fi
[[ ! -s $TEST_LOG ]]
rm -f "$TEST_MARKER"
APPROVED_RELEASE_SHA="$GITHUB_SHA" bash "$temp/scripts/deploy.sh" production
grep -q '^railway up .*--environment production' "$TEST_LOG"
grep -q '^vercel deploy --prebuilt --prod --skip-domain' "$TEST_LOG"
grep -q '^vercel promote https://preview.vercel.app --yes' "$TEST_LOG"
if grep -q '^vercel alias set' "$TEST_LOG"; then exit 1; fi

printf '%s\n' 'Staging deployment, stale readiness, preview protection, and approved production release checks passed'
