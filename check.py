"""Check the compiled node and a temporary tenant package with the local CLI."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--full", action="store_true", help="Check extra input and config cases")
args = parser.parse_args()
full = args.full or os.getenv("CHECK_FULL") == "1"
cli = [os.getenv("WORMATION_SERVER", "wormation-server"), "plugin"]


def run_node(artifact, items="items.json", config=None):
    """Run the actual WASM. Omitting --config exercises the guest's default."""
    command = [*cli, "test", artifact, "--items", items]
    if config is not None:
        command.extend(["--config", config])
    output = subprocess.check_output(command, text=True)
    # The CLI can print host logs before the JSON object keyed by output port.
    lines = output.splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.lstrip().startswith("{"))
    return json.loads("".join(lines[start:]))


# Pack into a fresh directory so checks leave any release artifact untouched.
with tempfile.TemporaryDirectory() as tmp:
    bundle = Path(tmp) / "hello.wormation-plugin"
    subprocess.run(
        [*cli, "pack", "--manifest", "manifest.toml", "--component", "plugin.wasm", "--output", bundle],
        check=True,
    )
    manifest = json.loads(bundle.read_text())["manifest"]
    assert not manifest.get("hosts") and not manifest.get("http_credential")
    if manifest.get("icon", "").startswith("plugin:"):
        icon = manifest["icon"].removeprefix("plugin:")
        assert manifest["icons"][icon].startswith("<svg")

    # Compare complete port contents to catch lost fields or reordered items.
    expected = json.loads(Path("expected.json").read_text())
    for artifact in ("plugin.wasm", bundle):
        assert run_node(artifact) == expected
        assert run_node(artifact, config="config.json") == {"main": [
            {"name": "Ada", "message": "Hi Ada"},
            {"name": "Lin", "id": 2, "message": "Hi Lin"},
            {"id": 3, "message": "Hi world"},
        ]}

    # Explicit invalid values must fail, even though a missing greeting is valid.
    config = Path(tmp) / "invalid.json"
    for value in (["   ", 42, None, False] if full else ["   "]):
        config.write_text(json.dumps({"greeting": value}))
        result = subprocess.run(
            [*cli, "test", bundle, "--items", "items.json", "--config", config],
            check=False, capture_output=True, text=True,
        )
        assert result.returncode != 0 and "greeting must be a non-empty string" in result.stderr, result

    # Large inputs trigger Python's garbage collector, which must stay off in guest.py.
    items = Path(tmp) / "large.json"
    rows = [{"name": "Ada", "id": n, "lines": [{"n": i, "text": "x" * 40} for i in range(20)]} for n in range(1000)]
    items.write_text(json.dumps(rows))
    assert run_node(bundle, items) == {"main": [{**row, "message": "Hello Ada"} for row in rows]}

    if full:
        items = Path(tmp) / "items.json"
        items.write_text("[]")
        assert run_node(bundle, items) == {"main": []}
        items.write_text('[{"name":"  "},{"name":7},{"name":" Ada ","message":"old"}]')
        assert run_node(bundle, items) == {"main": [
            {"name": "  ", "message": "Hello world"},
            {"name": 7, "message": "Hello world"},
            {"name": " Ada ", "message": "Hello Ada"},
        ]}

print("All plugin checks passed.")
