#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

origin=${LIGHTHOUSE_ORIGIN:-http://localhost:13000}
runner=${LIGHTHOUSE_BIN:-lighthouse}
runs=${LIGHTHOUSE_RUNS:-3}
if ! [[ $runs =~ ^[1-9][0-9]*$ ]]; then
    printf '%s\n' 'LIGHTHOUSE_RUNS must be a positive integer.' >&2
    exit 2
fi
if [[ $("$runner" --version) != 13.7.0 ]]; then
    printf '%s\n' 'This baseline requires Lighthouse 13.7.0.' >&2
    exit 2
fi
output=$(mktemp -d "${TMPDIR:-/tmp}/credevia-lighthouse.XXXXXXXX")
printf 'Local Lighthouse reports are in %s\n' "$output"
status=0
for device in mobile desktop; do
    preset=()
    if [[ $device == desktop ]]; then preset=(--preset=desktop); fi
    for route in home example privacy plan; do
        path="/$route"
        if [[ $route == home ]]; then path=/; fi
        for ((sample=1; sample<=runs; sample++)); do
            report="$output/$device-$route-$sample.json"
            "$runner" "${origin%/}$path" "${preset[@]}" --quiet \
                --only-categories=performance,best-practices,accessibility \
                --chrome-flags="${LIGHTHOUSE_CHROME_FLAGS:---headless}" \
                --output=json --output-path="$report"
            if ! node - "$report" "$device" "$path" "$sample" <<'JS'
const { readFileSync } = require('node:fs');
const [file, device, path, sample] = process.argv.slice(2);
const { categories, audits, runtimeError } = JSON.parse(readFileSync(file, 'utf8'));
if (runtimeError) throw new Error(runtimeError.message);
const performance = categories.performance.score;
const bestPractices = categories['best-practices'].score;
const accessibility = categories.accessibility.score;
const lcp = Math.round(audits['largest-contentful-paint'].numericValue);
const tbt = Math.round(audits['total-blocking-time'].numericValue);
const cls = audits['cumulative-layout-shift'].numericValue.toFixed(3);
console.log(`${device} ${path} #${sample} Performance ${performance * 100}, Best Practices ${bestPractices * 100}, Accessibility ${accessibility * 100} (LCP ${lcp} ms, TBT ${tbt} ms, CLS ${cls})`);
process.exitCode = performance >= 0.99 && bestPractices === 1 ? 0 : 1;
JS
            then
                status=1
            fi
        done
    done
done
exit "$status"
