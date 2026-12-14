import json

from componentize_py_types import Err
from wit.exports.rustmation.node_v0_2 import node
from wit.imports.rustmation.node_v0_2 import host
from wit.imports.rustmation.node_v0_2.types import (
    Descriptor,
    NodeError_Config,
    NodeError_Execution,
    NodeResult_Output,
    PortItems,
)

POSTMAN_ECHO_URL = "https://postman-echo.com/post"
MAX_ECHO_ITEMS = 10


def _parse_bool(value, name):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    raise Err(NodeError_Config(f"{name} must be a boolean"))


def _parse_repeat(value):
    if value is None:
        return 1
    if isinstance(value, bool):
        raise Err(NodeError_Config("repeat must be an integer between 1 and 5"))
    if isinstance(value, int) and 1 <= value <= 5:
        return value
    if isinstance(value, float) and value.is_integer() and 1 <= int(value) <= 5:
        return int(value)
    raise Err(NodeError_Config("repeat must be an integer between 1 and 5"))


def _parse_extra_fields(value):
    if value is None:
        return {}
    if not isinstance(value, list):
        raise Err(NodeError_Config("extraFields must be an array of {name, value} string pairs"))
    extras = {}
    for entry in value:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("name"), str)
            or not isinstance(entry.get("value"), str)
        ):
            raise Err(NodeError_Config("extraFields must be an array of {name, value} string pairs"))
        key = entry["name"].strip()
        if key:
            extras[key] = entry["value"]
    return extras


def _call_echo(message, name, note, extras):
    payload = {"message": message, "name": name}
    if note is not None:
        payload["note"] = note
    if extras:
        payload["extras"] = extras

    try:
        response = host.http_fetch(
            host.HttpRequest(
                method="POST",
                url=POSTMAN_ECHO_URL,
                headers=[
                    ("content-type", "application/json"),
                    ("accept", "application/json"),
                ],
                body=json.dumps(payload).encode("utf-8"),
            )
        )
    except Err as error:
        raise Err(NodeError_Execution(str(error.value)))

    if response.status < 200 or response.status >= 300:
        raise Err(NodeError_Execution(f"Postman Echo returned HTTP {response.status}"))

    try:
        parsed = json.loads(response.body.decode("utf-8"))
    except Exception:
        raise Err(NodeError_Execution("Postman Echo returned invalid JSON"))
    if not isinstance(parsed, dict):
        raise Err(NodeError_Execution("Postman Echo returned invalid JSON"))

    url = parsed.get("url") if isinstance(parsed.get("url"), str) else POSTMAN_ECHO_URL
    data = parsed["json"] if parsed.get("json") is not None else parsed.get("data")
    headers = parsed.get("headers") if isinstance(parsed.get("headers"), dict) else {}
    return {
        "status": response.status,
        "url": url,
        "data": data,
        "headers": headers,
    }


@node.guest
class HelloPython:
    def descriptors(self):
        return [
            Descriptor(
                kind="example.hello-python",
                display_name="Hello World (Python)",
                category="Examples",
                description="Formats a greeting using host-rendered fields, dynamic ports, and an optional Postman Echo call.",
                icon="message-square",
                inputs=["main"],
                outputs=["main"],
                dynamic_outputs=True,
                config_schema=json.dumps(
                    {
                        "fields": [
                            {
                                "name": "mode",
                                "label": "Greeting mode",
                                "type": "select",
                                "default": "standard",
                                "options": [
                                    {"value": "standard", "label": "Standard"},
                                    {"value": "custom", "label": "Custom"},
                                ],
                            },
                            {
                                "name": "greeting",
                                "label": "Custom greeting",
                                "type": "string",
                                "default": "Hello",
                                "placeholder": "Welcome",
                                "showIf": {"mode": ["custom"]},
                            },
                            {
                                "name": "note",
                                "label": "Note",
                                "type": "text",
                                "default": "",
                                "placeholder": "Optional note added to each item",
                            },
                            {
                                "name": "repeat",
                                "label": "Repeat count",
                                "type": "number",
                                "default": 1,
                            },
                            {
                                "name": "uppercase",
                                "label": "Uppercase",
                                "type": "boolean",
                                "default": False,
                            },
                            {
                                "name": "extraFields",
                                "label": "Extra fields",
                                "type": "keyValue",
                                "default": [],
                            },
                            {
                                "name": "splitUnnamed",
                                "label": "Route unnamed items separately",
                                "type": "boolean",
                                "default": False,
                            },
                            {
                                "name": "callPostmanEcho",
                                "label": "Send to Postman Echo",
                                "type": "boolean",
                                "default": False,
                            },
                        ]
                    }
                ),
            )
        ]

    def output_ports(self, kind, config):
        try:
            parsed = json.loads(config)
            if isinstance(parsed, dict) and parsed.get("splitUnnamed") is True:
                return ["main", "unnamed"]
        except Exception:
            pass
        return ["main"]

    def execute(self, kind, context):
        try:
            config = json.loads(context.config)
        except Exception as error:
            raise Err(NodeError_Config(str(error)))
        if not isinstance(config, dict):
            raise Err(NodeError_Config("config must be a JSON object"))

        raw_mode = config.get("mode")
        mode = "standard" if raw_mode is None else raw_mode
        if mode not in ("standard", "custom"):
            raise Err(NodeError_Config("mode must be 'standard' or 'custom'"))

        if mode == "custom":
            raw_greeting = config.get("greeting")
            if not isinstance(raw_greeting, str) or not raw_greeting.strip():
                raise Err(NodeError_Config("greeting must be a non-empty string"))
            prefix = raw_greeting.strip()
        else:
            prefix = "Hello"

        raw_note = config.get("note")
        if raw_note is None:
            note = None
        elif isinstance(raw_note, str):
            trimmed = raw_note.strip()
            note = trimmed if trimmed else None
        else:
            raise Err(NodeError_Config("note must be a string"))

        repeat = _parse_repeat(config.get("repeat"))
        uppercase = _parse_bool(config.get("uppercase"), "uppercase")
        extras = _parse_extra_fields(config.get("extraFields"))
        split_unnamed = _parse_bool(config.get("splitUnnamed"), "splitUnnamed")
        call_postman_echo = _parse_bool(config.get("callPostmanEcho"), "callPostmanEcho")
        raw_credential = config.get("credential")
        credential_configured = isinstance(raw_credential, str) and bool(raw_credential.strip())

        main = next((entry.items for entry in context.inputs if entry.port == "main"), "[]")
        try:
            items = json.loads(main)
        except Exception as error:
            raise Err(NodeError_Execution(str(error)))
        if not isinstance(items, list):
            raise Err(NodeError_Execution("expected an array of items"))
        if call_postman_echo and len(items) > MAX_ECHO_ITEMS:
            raise Err(NodeError_Config(f"callPostmanEcho supports at most {MAX_ECHO_ITEMS} items per run"))

        host.log(
            host.LogLevel.INFO,
            f"Processing {len(items)} item(s) in {mode} mode (postman_echo={str(call_postman_echo).lower()})",
        )

        main_items = []
        unnamed_items = []

        for item in items:
            if not isinstance(item, dict):
                raise Err(NodeError_Execution("expected an object item"))
            raw_name = item.get("name")
            has_name = isinstance(raw_name, str) and bool(raw_name.strip())
            name = raw_name.strip() if has_name else "world"

            single = f"{prefix} {name}"
            message = ", ".join([single] * repeat)
            if uppercase:
                message = message.upper()

            out = dict(item)
            out["message"] = message
            out["credentialConfigured"] = credential_configured
            if note is not None:
                out["note"] = note
            if extras:
                out["extras"] = dict(extras)
            if call_postman_echo:
                out["echo"] = _call_echo(message, name, note, extras)

            if split_unnamed and not has_name:
                unnamed_items.append(out)
            else:
                main_items.append(out)

        outputs = [PortItems("main", json.dumps(main_items))]
        if split_unnamed:
            outputs.append(PortItems("unnamed", json.dumps(unnamed_items)))
        return NodeResult_Output(outputs)
