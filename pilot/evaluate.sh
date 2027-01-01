#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec .train/bin/python model.py "$(basename "$0" .sh)" "${TRAIN:?}" "${TEST:?}" "${RUN:?}"
