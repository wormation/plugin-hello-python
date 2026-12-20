"""Default-world JSON integration example. The greeting and clock do not import it."""
import json

from wormation_plugin_sdk import forms as f
from wormation_plugin_sdk.guest import Err, host, types

CONFIG_SCHEMA = json.dumps(f.schema({"fields": [
    f.toggle("useRawData", "Raw data (full response)", widget="checkbox",
             default=False, runtimeExpression=False,
             description="Include status, headers and body in one item per request."),
]}), separators=(",", ":"))

MAX_REQUESTS = 16
MAX_ITEMS = 100_000
MAX_BYTES = 16 * 1024 * 1024


def _response_rows(response, raw):
    if not 200 <= response.status < 300:
        raise Err(types.NodeError_Execution(f"API returned HTTP {response.status}"))
    try:
        body = json.loads(response.body.decode("utf-8")) if response.body else None
    except (ValueError, RecursionError):
        raise Err(types.NodeError_Execution("API returned invalid JSON")) from None

    # Check service-specific errors here, before choosing the output shape.
    if raw:
        headers = {}
        for key, value in response.headers:
            headers[key] = f"{headers[key]}, {value}" if key in headers else value
        return [{"status": response.status, "headers": headers, "body": body}]
    if isinstance(body, list):
        return body
    return [{} if body is None else body]


def fetch_items(config: dict, requests: list[host.HttpRequest]) -> types.PortItems:
    """Pass one prepared request per input, in order, for the entire execution."""
    raw = config.get("useRawData", False)
    if not isinstance(raw, bool):
        raise Err(types.NodeError_Config("useRawData must be a boolean"))
    if len(requests) > MAX_REQUESTS:
        raise Err(types.NodeError_Config("At most 16 requests per execution"))

    output = bytearray(b"[")
    count = 0
    for request in requests:
        try:
            response = host.http_fetch(request)  # Host applies credentials and redaction.
        except Err:
            raise Err(types.NodeError_Execution("HTTP request failed")) from None
        rows = _response_rows(response, raw)
        if count + len(rows) > MAX_ITEMS:
            raise Err(types.NodeError_Execution("Output item limit exceeded"))
        for row in rows:
            item = row if isinstance(row, dict) else {"value": row}
            try:
                encoded = json.dumps(item, ensure_ascii=False, allow_nan=False,
                                     separators=(",", ":")).encode("utf-8")
            except (ValueError, RecursionError):
                raise Err(types.NodeError_Execution("API returned invalid JSON")) from None
            # Include the separating comma and reserve space for the closing bracket.
            if len(output) + (1 if count else 0) + len(encoded) + 1 > MAX_BYTES:
                raise Err(types.NodeError_Execution("Output byte limit exceeded"))
            if count:
                output.extend(b",")
            output.extend(encoded)
            count += 1
    output.extend(b"]")
    return types.PortItems("main", output.decode("utf-8"))
