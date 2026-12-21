# List all available recipes.
default:
    just --list

# Prefer an explicit CLI path, then PATH, then a nearby Wormation checkout.
export WORMATION_SERVER := env('WORMATION_SERVER', ```
    command -v wormation-server ||
    command -v ../wormation/target/debug/wormation-server ||
    command -v ../../wormation/target/debug/wormation-server ||
    echo wormation-server
    ```)

# Build plugin.wasm.
build:
    sh build.sh

# Run the sample items with the greeting in config.json.
run: build
    "$WORMATION_SERVER" plugin test plugin.wasm --items items.json --config config.json

# Build a versioned package for tenant upload.
package: build
    #!/bin/sh
    set -eu
    # Use the package ID and version from the manifest, even after a rename.
    bundle=$(python3 -c 'import tomllib; print("{id}-{version}.wormation-plugin".format(**tomllib.load(open("manifest.toml", "rb"))))')
    # The packer needs a fresh path. Replace a previous local build only on success.
    out=$(mktemp -d .pack.XXXXXX)
    trap 'rm -rf "$out"' EXIT
    "$WORMATION_SERVER" plugin pack --manifest manifest.toml --component plugin.wasm --output "$out/$bundle"
    mv "$out/$bundle" "./$bundle"
    echo "Created $bundle"

# Build and test the component and a temporary package.
test: build
    python3 check.py

# Check the lockfile and run the full suite, including empty input and invalid settings.
validate: build
    uv lock --check
    python3 check.py --full
