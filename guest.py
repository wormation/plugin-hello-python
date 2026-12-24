"""Hello World: Wormation calls the three methods below through WebAssembly."""
import gc
import json

from wormation_plugin_sdk import forms
from wormation_plugin_sdk.guest import Err, node, types

# Garbage collection reads a clock that the build stubs out, so a large input would
# crash the node. Each run starts a fresh instance, so nothing accumulates.
gc.disable()

# Use the same default in the editor and when a caller omits the setting.
DEFAULT_GREETING = "Hello"

# The first argument is the saved JSON key. The second is the editor label.
greeting_field = forms.text(
    "greeting",
    "Greeting",
    description="Text to put before each name.",
    default=DEFAULT_GREETING,
    required=True,
)
# Validate the whole form once. The host expects a JSON string in the descriptor.
CONFIG_SCHEMA = json.dumps(forms.schema({"fields": [greeting_field]}), separators=(",", ":"))


# The SDK exports this class as the guest. No Python main() function is needed.
@node.guest
class HelloPython:
    def descriptors(self):
        """Discovery: describe the node, its connections and its settings."""
        return [
            types.Descriptor(
                kind="example.hello-python",  # Must match kinds in manifest.toml.
                display_name="Hello World (Python)",
                category="Data",  # Palette section for item transforms.
                description="Writes a greeting to each item's message field.",
                icon="plugin:hello",  # Defined under [icons] in manifest.toml.
                inputs=["main"],
                outputs=["main"],
                dynamic_outputs=False,  # The same port is available for every config.
                config_schema=CONFIG_SCHEMA,
            )
        ]

    def output_ports(self, kind, config):
        """Required by the SDK. With fixed ports the host uses outputs above."""
        return ["main"]

    def execute(self, kind, context):
        """Run once for all input items. This plugin handles a single kind."""
        # A caller can bypass the editor. Report invalid settings as config errors.
        try:
            config = json.loads(context.config)
        except ValueError:
            raise Err(types.NodeError_Config("config must be valid JSON")) from None
        if not isinstance(config, dict):
            raise Err(types.NodeError_Config("config must be a JSON object"))
        greeting = config.get("greeting", DEFAULT_GREETING)
        if not isinstance(greeting, str) or not greeting.strip():
            raise Err(types.NodeError_Config("greeting must be a non-empty string"))
        greeting = greeting.strip()

        # Each input port carries a JSON array. A missing main port means no items.
        main = next((port.items for port in context.inputs if port.port == "main"), "[]")
        try:
            items = json.loads(main)
        except ValueError:
            raise Err(types.NodeError_Execution("main must contain valid JSON")) from None
        if not isinstance(items, list):
            raise Err(types.NodeError_Execution("expected an array of items"))

        # Customize this loop first. Set only message to preserve all other fields.
        for item in items:
            if not isinstance(item, dict):
                raise Err(types.NodeError_Execution("expected an object item"))
            name = item.get("name")
            name = name.strip() if isinstance(name, str) else ""
            item["message"] = f"{greeting} {name or 'world'}"

        # Return one JSON array per output port, keeping the original item order.
        output = types.PortItems("main", json.dumps(items))
        return types.NodeResult_Output([output])
