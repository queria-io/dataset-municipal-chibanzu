#!/usr/bin/env bash
export FDL_ASSETS="${FDL_ASSETS:-$PWD/licenses}"
set -euo pipefail
# Resolve once for the normal build. Record the actual DuckLake input even
# when this upstream has no v2 catalog yet.
if [[ $# == 0 || ( ${1:-} == python && ${2:-} == main.py ) ]]; then
    base="https://data.queria.io/datasets/queria/geospatial"
    id="$(curl --fail --silent --show-error --retry 3 --max-time 60 "$base/refs/heads/main")"
    if [[ ! "$id" =~ ^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$ ]]; then
        echo "Invalid version from $base/refs/heads/main" >&2
        exit 1
    fi
    export UPSTREAM_GEOSPATIAL="versions/$id/"
    export FDL_MESSAGE="${FDL_MESSAGE:-build}

Upstream-geospatial: $base/${UPSTREAM_GEOSPATIAL}metadata.db"
fi
exec "$(dirname "$0")/../shared/scripts/build-fdl.sh" "$@"
