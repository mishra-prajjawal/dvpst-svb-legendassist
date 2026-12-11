#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir "$temp/bin"
export PATH="$temp/bin:$PATH" TEST_LOG="$temp/commands"
export GITHUB_REF=refs/heads/main GITHUB_EVENT_NAME=workflow_dispatch
export GITHUB_SHA=0123456789012345678901234567890123456789
export RELEASE_CANDIDATE="$GITHUB_SHA"
export VERCEL_ORG_ID=synthetic VERCEL_PROJECT_ID=synthetic VERCEL_TOKEN=synthetic
export VERCEL_AUTOMATION_BYPASS_SECRET=synthetic PRODUCTION_WEB_ORIGIN=https://production.invalid
unset APPROVED_EXAMPLE_SHA

cat > "$temp/bin/vercel" <<'STUB'
#!/usr/bin/env bash
set -eu
printf 'vercel %s\n' "$1" >> "$TEST_LOG"
case $1 in
    deploy)
        [[ $2 == --prebuilt && $3 == --prod && $4 == --skip-domain ]]
        [[ $(ls .vercel/output/static | sort | paste -sd ' ') == 'credevia-icon.svg example.css example.html privacy.html' ]]
        [[ $(jq -r '.version' .vercel/output/config.json) == 3 ]]
        [[ $(jq -r '.orgId,.projectId' .vercel/project.json | sort -u) == synthetic ]]
        if grep -Eiq '<(script|form|input)\b|mailto:|Start a document check' .vercel/output/static/*.html; then exit 1; fi
        grep -Fq 'Unofficial recreation · Fictional case' .vercel/output/static/example.html
        grep -Fq 'href="#fixed">Try the fix' .vercel/output/static/example.html
        grep -Fq 'https://vercel.com/legal/privacy-notice' .vercel/output/static/privacy.html
        echo https://preview.vercel.app ;;
    inspect)
        id=dpl_candidate
        if [[ $2 == "$PRODUCTION_WEB_ORIGIN" ]]; then id=${TEST_SERVING_ID:-$id}; fi
        printf '{"id":"%s"}\n' "$id" ;;
    promote) [[ $2 == https://preview.vercel.app ]] ;;
    *) exit 1 ;;
esac
STUB
cat > "$temp/bin/curl" <<'STUB'
#!/usr/bin/env bash
set -eu
url=${*: -1}
body=/dev/null headers=/dev/null bypass=false
while (( $# )); do
    case $1 in -D) headers=$2 ;; -o) body=$2 ;; -H) bypass=true ;; esac
    shift
done
if [[ $url == "$PRODUCTION_WEB_ORIGIN"/* && $bypass == true ]]; then exit 1; fi
if [[ $url == https://preview.vercel.app/* && $bypass == false ]]; then
    if [[ $url == "${TEST_EXPOSED_URL:-}" ]]; then echo 200; else echo 401; fi
    exit
fi
case $url in
    */api/v1/institutions|*/plan) echo "${TEST_STATIC_PRIVATE_STATUS:-404}"; exit ;;
    */privacy) cat .vercel/output/static/privacy.html > "$body" ;;
    *) cat .vercel/output/static/example.html > "$body" ;;
esac
printf "content-security-policy: script-src '%s'\r\n" "${TEST_STATIC_SCRIPT_SOURCE:-none}" > "$headers"
echo 200
STUB
chmod +x "$temp/bin/"{vercel,curl}

deploy() { bash "$root/scripts/deploy-example.sh"; }
if APPROVED_RELEASE_SHA="$GITHUB_SHA" deploy 2>/dev/null; then exit 1; fi
if GITHUB_REF=refs/tags/main APPROVED_EXAMPLE_SHA="$GITHUB_SHA" deploy 2>/dev/null; then exit 1; fi
if GITHUB_EVENT_NAME=pull_request APPROVED_EXAMPLE_SHA="$GITHUB_SHA" deploy 2>/dev/null; then exit 1; fi
if RELEASE_CANDIDATE=old APPROVED_EXAMPLE_SHA="$GITHUB_SHA" deploy 2>/dev/null; then exit 1; fi
[[ ! -e $TEST_LOG ]]

export APPROVED_EXAMPLE_SHA="$GITHUB_SHA"
for failure in root example privacy private_routes policy; do
    : > "$TEST_LOG"
    case $failure in
        root) export TEST_EXPOSED_URL=https://preview.vercel.app/ ;;
        example|privacy) export TEST_EXPOSED_URL="https://preview.vercel.app/$failure" ;;
        private_routes) export TEST_STATIC_PRIVATE_STATUS=200 ;;
        policy) export TEST_STATIC_SCRIPT_SOURCE=self ;;
    esac
    if deploy 2>/dev/null; then exit 1; fi
    if grep -Fxq 'vercel promote' "$TEST_LOG"; then exit 1; fi
    unset TEST_EXPOSED_URL TEST_STATIC_PRIVATE_STATUS TEST_STATIC_SCRIPT_SOURCE
done

if TEST_SERVING_ID=dpl_previous deploy 2>/dev/null; then exit 1; fi
: > "$TEST_LOG"
deploy
[[ $(cat "$TEST_LOG") == $'vercel deploy\nvercel inspect\nvercel promote\nvercel inspect' ]]
printf '%s\n' 'Example approval, protected pages, private routes, and serving deployment checks passed'
