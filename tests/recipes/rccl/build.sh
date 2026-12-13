#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
share="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
rocm="${ROCM_PATH:-/opt/rocm}"
g++ -D__HIP_PLATFORM_AMD__ -I"$rocm/include" "$share/all_reduce.cpp" \
    -L"$rocm/lib" -lrccl -lamdhip64 -o /tmp/all_reduce
