"""Offline tests for the HTTP example and the greeting's optional Echo call."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

import wormation_plugin_sdk as sdk

# Native CPython needs the WIT records that componentize-py supplies inside WASM.
with tempfile.TemporaryDirectory() as bindings:
    subprocess.run(["componentize-py", "-d", sdk.wit_path(), "-w", "plugin",
                    "bindings", bindings], check=True)
    sys.path.insert(0, bindings)
    from wormation_plugin_sdk.guest import Err, host, types
    from examples import http_items
    import guest
    sys.path.pop(0)


def reply(body):
    return host.HttpResponse(200, [("x-test", "[redacted]")],
                             json.dumps(body, ensure_ascii=False).encode())


class HttpItemsTest(unittest.TestCase):
    def setUp(self):
        self.fetch = self.enterContext(patch.object(host, "http_fetch"))

    def run_requests(self, config, replies):
        requests = [host.HttpRequest("GET", f"https://api.example/{i}", [], None)
                    for i in range(len(replies))]
        self.fetch.reset_mock()
        self.fetch.side_effect = replies
        port = http_items.fetch_items(config, requests)
        self.assertEqual(self.fetch.call_args_list, [call(r) for r in requests])
        self.assertEqual(port.port, "main")
        return json.loads(port.items)

    def test_shared_fixtures(self):
        for case in json.loads(Path("examples/http-items.json").read_text(encoding="utf-8")):
            for config in ({}, {"useRawData": False}, {"useRawData": True}):
                with self.subTest(case=case, config=config):
                    actual = self.run_requests(config, [reply(case["body"])])
                    expected = case["items"]
                    if config.get("useRawData"):
                        expected = [{"status": 200, "headers": {"x-test": "[redacted]"},
                                     "body": case["body"]}]
                    # Python equality alone would accept False in place of 0.
                    self.assertEqual(json.dumps(actual, sort_keys=True),
                                     json.dumps(expected, sort_keys=True))

    def test_order_and_empty_results(self):
        empty = host.HttpResponse(204, [], b"")
        self.assertEqual(self.run_requests({}, [empty]), [{}])
        self.assertEqual(self.run_requests({}, [reply([]), reply([1, 2])]),
                         [{"value": 1}, {"value": 2}])
        self.assertEqual(self.run_requests({}, [reply([1, 2]), reply(3)]),
                         [{"value": 1}, {"value": 2}, {"value": 3}])
        self.assertEqual(self.run_requests({"useRawData": True}, [empty, reply([])]), [
            {"status": 204, "headers": {}, "body": None},
            {"status": 200, "headers": {"x-test": "[redacted]"}, "body": []},
        ])

    def test_static_flag_and_preflight(self):
        self.assertEqual(json.loads(http_items.CONFIG_SCHEMA)["fields"], [{
            "name": "useRawData", "label": "Raw data (full response)", "type": "boolean",
            "widget": "checkbox", "default": False, "runtimeExpression": False,
            "description": "Include status, headers and body in one item per request.",
        }])
        for invalid in ("false", 0, 1, None, [], {}):
            with self.assertRaises(Err) as error:
                self.run_requests({"useRawData": invalid}, [reply([])])
            self.assertIsInstance(error.exception.value, types.NodeError_Config)
            self.fetch.assert_not_called()
        with self.assertRaises(Err) as error:
            self.run_requests({}, [reply({})] * 17)
        self.assertIsInstance(error.exception.value, types.NodeError_Config)
        self.fetch.assert_not_called()

    def test_failures_stop_without_retry_or_body_disclosure(self):
        for bad, message in [
            (host.HttpResponse(503, [], b"private"), "API returned HTTP 503"),
            (host.HttpResponse(200, [], b"{private"), "API returned invalid JSON"),
            (host.HttpResponse(200, [], b"\xff"), "API returned invalid JSON"),
            (host.HttpResponse(200, [], b"NaN"), "API returned invalid JSON"),
            (Err("private"), "HTTP request failed"),
        ]:
            for raw in (False, True):
                with self.assertRaises(Err) as error:
                    self.run_requests({"useRawData": raw}, [reply([]), bad, reply(3)])
                self.assertEqual(error.exception.value, types.NodeError_Execution(message))
                self.assertEqual(self.fetch.call_count, 2)

    def test_cumulative_item_limit_before_expansion(self):
        almost = reply([0] * 99_999)
        self.assertEqual(len(self.run_requests({}, [almost, reply(0)])), 100_000)
        with self.assertRaises(Err) as error:
            self.run_requests({}, [almost, reply([0, 1]), reply(2)])
        self.assertEqual(error.exception.value, types.NodeError_Execution("Output item limit exceeded"))
        self.assertEqual(self.fetch.call_count, 2)

    def test_cumulative_utf8_bytes_include_punctuation(self):
        self.assertEqual(http_items.MAX_BYTES, 16 * 1024 * 1024)
        for raw in (False, True):
            config = {"useRawData": raw}
            replies = [reply("ü"), reply("👋")]
            expected = self.run_requests(config, replies)
            size = len(json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode())
            with patch.object(http_items, "MAX_BYTES", size):
                self.assertEqual(self.run_requests(config, replies), expected)
            with patch.object(http_items, "MAX_BYTES", size - 1), self.assertRaises(Err) as error:
                self.run_requests(config, replies)
            self.assertEqual(error.exception.value, types.NodeError_Execution("Output byte limit exceeded"))

    def test_greeting_and_redacted_echo(self):
        self.enterContext(patch.object(host, "log"))
        hello = guest.HelloPython()
        self.assertNotIn("useRawData", hello.descriptors()[0].config_schema)
        inputs = [types.PortItems("main", '[{"id":7,"name":"Ada"}]')]
        context = types.Context("node", "run", "{}", "{}", inputs, False)
        result = hello.execute("example.hello-python", context)
        self.fetch.assert_not_called()
        greeting = {"id": 7, "name": "Ada", "message": "Hello Ada", "credentialConfigured": False}
        self.assertEqual(json.loads(result.value[0].items), [greeting])

        payload = {"message": "Hello Ada", "name": "Ada"}
        headers = {"authorization": "[redacted]"}
        self.fetch.return_value = reply({"json": payload, "headers": headers})
        context.config = '{"callPostmanEcho":true,"credential":"dummy-id"}'
        result = hello.execute("example.hello-python", context)
        self.fetch.assert_called_once_with(host.HttpRequest(
            "POST", "https://postman-echo.com/post",
            [("content-type", "application/json"), ("accept", "application/json")],
            json.dumps(payload).encode(),
        ))
        self.assertEqual(json.loads(result.value[0].items), [{
            **greeting, "credentialConfigured": True,
            "echo": {"status": 200, "url": "https://postman-echo.com/post",
                     "data": payload, "headers": headers},
        }])
