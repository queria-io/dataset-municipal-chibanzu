#!/usr/bin/env bash
export FDL_ASSETS="${FDL_ASSETS:-$PWD/licenses}"
exec "$(dirname "$0")/../shared/scripts/build-fdl.sh" "$@"
