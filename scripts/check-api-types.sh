#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
npx --yes openapi-typescript@7.13.0 contracts/openapi.json -o contracts/client.d.ts "$@"
