#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/app/project}"
RUN_TAG="${RUN_TAG:-2hour}"

cd "$PROJECT_DIR"
python main.py --run-tag "$RUN_TAG"
