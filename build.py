"""Compile a Python guest using the interface shipped with the locked SDK."""
import hashlib
import subprocess
import sys
from pathlib import Path

import wormation_plugin_sdk as sdk

if sys.argv[1:]:
    raise SystemExit("usage: sh build.sh")

# Check the interface against the digest from the SDK's release.json.
wit = sdk.wit_path()
pin = Path("sdk-wit.sha256")
digest = hashlib.sha256((wit / "node.wit").read_bytes()).hexdigest()
if digest != pin.read_text().strip():
    raise SystemExit(f"SDK WIT does not match {pin}")

subprocess.run([
    # The "plugin" world defines the host functions and the guest's entry points.
    "componentize-py", "-d", str(wit), "-w", "plugin", "componentize",
    # Search the project and the installed SDK for Python modules.
    "-p", ".", "-p", str(Path(sdk.__file__).parent.parent),
    # Stub operating system calls and compile the module guest.py into plugin.wasm.
    "--stub-wasi", "guest", "-o", "plugin.wasm",
], check=True)
