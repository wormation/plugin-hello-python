set -eu
uvx componentize-py@0.26.0 -d wit -w plugin componentize -p . --stub-wasi guest -o plugin.wasm
