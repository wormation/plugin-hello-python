set -eu
if [ -n "${SDK_WHEEL:-}" ]; then
    exec uv run --isolated --no-project --with "$SDK_WHEEL" --with componentize-py==0.26.0 python build.py "$@"
fi
exec uv run --locked python build.py "$@"
