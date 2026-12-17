"""Use the same installed contract for Python imports and componentization."""
import hashlib
import subprocess
import sys
from pathlib import Path

import wormation_plugin_sdk as sdk

if sys.argv[1:] not in ([], ["clock"]):
    raise SystemExit("usage: sh build.sh [clock]")
clock = bool(sys.argv[1:])
wit = sdk.wit_v3_path() if clock else sdk.wit_path()
digest = hashlib.sha256((wit / "node.wit").read_bytes()).hexdigest()
pin = Path("clock-wit.sha256" if clock else "sdk-wit.sha256")
if digest != pin.read_text().strip():
    raise SystemExit(f"SDK WIT does not match {pin}")

subprocess.run([
    "componentize-py", "-d", str(wit), "-w", "plugin-v3" if clock else "plugin", "componentize",
    "-p", ".", "-p", str(Path(sdk.__file__).parent.parent),
    "--stub-wasi", "clock" if clock else "guest", "-o", "clock.wasm" if clock else "plugin.wasm",
], check=True)
