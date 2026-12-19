#!/bin/bash

# SPDX-FileCopyrightText: 2024 Jan Matyas <info@janmatyas.net>
#
# SPDX-License-Identifier: MIT

SCRIPT_DIR=$( cd -- "$( dirname -- "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )

cd "$SCRIPT_DIR"

if [[ "${1:-}" != "--no-modify-pythonpath" ]]; then
    export PYTHONPATH="${SCRIPT_DIR}/src"
fi

python3 -m pytest tests_unit/ -vv