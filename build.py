"""Use the same installed contract for Python imports and componentization."""
import hashlib
import subprocess
from pathlib import Path

import wormation_plugin_sdk as sdk

wit = sdk.wit_path()
digest = hashlib.sha256((wit / "node.wit").read_bytes()).hexdigest()
if digest != Path("sdk-wit.sha256").read_text().strip():
    raise SystemExit("SDK WIT does not match sdk-wit.sha256")

subprocess.run([
    "componentize-py", "-d", str(wit), "-w", "plugin", "componentize",
    "-p", ".", "-p", str(Path(sdk.__file__).parent.parent),
    "--stub-wasi", "guest", "-o", "plugin.wasm",
], check=True)
