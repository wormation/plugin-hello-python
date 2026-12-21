#!/bin/sh
set -eu

# SDK maintainers can test an unpublished wheel in a separate environment.
if [ -n "${SDK_WHEEL:-}" ]; then
    exec uv run --isolated --no-project --with "$SDK_WHEEL" --with componentize-py==0.26.0 python build.py "$@"
fi

# Normal builds use the exact dependencies in uv.lock.
exec uv run --locked python build.py "$@"
