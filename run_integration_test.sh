#!/bin/bash

# SPDX-FileCopyrightText: 2026 Jan Matyas <info@janmatyas.net>
#
# SPDX-License-Identifier: MIT

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

set -euo pipefail

if [[ "${1:-}" != "--no-modify-pythonpath" ]]; then
    export PYTHONPATH="$SCRIPT_DIR/src"
fi

python3 "$SCRIPT_DIR/tests_integration/test_with_gdbserver.py" \
    --gdbserver /usr/bin/gdbserver \
    --debuggee /usr/bin/true
