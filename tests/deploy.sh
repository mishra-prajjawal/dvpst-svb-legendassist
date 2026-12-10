#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp"/{bin,scripts,apps/{api,web/public}}
cp "$root/scripts/"{deploy.sh,build-example-release.py} "$temp/scripts/"
cp "$root/apps/web/public/"{example.html,example.css,credevia-icon.svg} "$temp/apps/web/public/"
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
    if [[ -d .vercel/output/static ]]; then
        [[ $(ls .vercel/output/static | sort | paste -sd ' ') == 'credevia-icon.svg example.css example.html privacy.html' ]]
        [[ $(jq -r '.version' .vercel/output/config.json) == 3 ]]
        [[ $(jq -r '.orgId,.projectId' .vercel/project.json | sort -u) == synthetic ]]
        ! grep -Eiq '<(script|form|input)\b|Start a document check' .vercel/output/static/example.html
        grep -Fq 'Fictional institutions' .vercel/output/static/example.html
        grep -Fq 'Sample &amp; Test' .vercel/output/static/privacy.html
        grep -Fq 'mailto:privacy@example.invalid' .vercel/output/static/privacy.html
        grep -Fq 'Delivery logs are kept for one day.' .vercel/output/static/privacy.html
    fi
    echo https://preview.vercel.app
elif [[ ${0##*/} == vercel && $1 == inspect ]]; then
    if [[ $2 == https://stage.invalid ]]; then
        printf '{"id":"%s"}\n' "${TEST_VERCEL_ID:-dpl_candidate}"
    else
        echo '{"id":"dpl_candidate"}'
    fi
elif [[ ${0##*/} == curl ]]; then
    if [[ -d .vercel/output/static ]]; then
        url=${*: -1}
        authorized=false
        if [[ " $* " == *' -H @'* || $url == https://production.invalid/* ]]; then authorized=true; fi
        body=/dev/null headers=/dev/null
        while (( $# )); do
            case $1 in -D) headers=$2 ;; -o) body=$2 ;; esac
            shift
        done
        if [[ $authorized == false ]]; then echo "${TEST_PREVIEW_STATUS:-401}"; exit; fi
        case $url in
            */api/v1/institutions|*/plan) echo "${TEST_STATIC_PRIVATE_STATUS:-404}"; exit ;;
            */privacy) cat .vercel/output/static/privacy.html > "$body" ;;
            *) cat .vercel/output/static/example.html > "$body" ;;
        esac
        printf 'content-security-policy: %s\r\n' "${TEST_STATIC_CSP:-script-src 'none'}" > "$headers"
        echo 200
        exit
    fi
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

: > "$TEST_LOG"
unset API_ORIGIN RAILWAY_TOKEN RAILWAY_SERVICE RAILWAY_PROJECT_ID
if APPROVED_RELEASE_SHA="$GITHUB_SHA" bash "$temp/scripts/deploy.sh" example 2>/dev/null; then exit 1; fi
if APPROVED_EXAMPLE_SHA="$GITHUB_SHA" bash "$temp/scripts/deploy.sh" production 2>/dev/null; then exit 1; fi
if APPROVED_EXAMPLE_SHA="$GITHUB_SHA" bash "$temp/scripts/deploy.sh" example 2>/dev/null; then exit 1; fi
[[ ! -s $TEST_LOG ]]

export APPROVED_EXAMPLE_SHA="$GITHUB_SHA" STATIC_PRIVACY_OPERATOR='Sample & Test'
export STATIC_PRIVACY_CONTACT=privacy@example.invalid STATIC_PRIVACY_LOG_RETENTION='Delivery logs are kept for one day.'
for failure in public private_routes policy; do
    : > "$TEST_LOG"
    case $failure in
        public) export TEST_PREVIEW_STATUS=200 ;;
        private_routes) export TEST_STATIC_PRIVATE_STATUS=200 ;;
        policy) export TEST_STATIC_CSP="script-src 'self'" ;;
    esac
    if bash "$temp/scripts/deploy.sh" example 2>/dev/null; then exit 1; fi
    if grep -Eq '^(railway |vercel (build|pull|promote))' "$TEST_LOG"; then exit 1; fi
    unset TEST_PREVIEW_STATUS TEST_STATIC_PRIVATE_STATUS TEST_STATIC_CSP
done
: > "$TEST_LOG"
bash "$temp/scripts/deploy.sh" example
grep -q '^vercel deploy --prebuilt --prod --skip-domain' "$TEST_LOG"
grep -q '^vercel promote https://preview.vercel.app --yes' "$TEST_LOG"
if grep -Eq '^(railway |vercel (build|pull))|curl .* -H .*production.invalid' "$TEST_LOG"; then exit 1; fi

printf '%s\n' 'Stale readiness, preview protection, scoped approvals, live and static release checks passed'
