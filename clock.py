import json

from wormation_plugin_sdk.v3.guest import host, node, types


@node.guest
class Clock:
    def descriptors(self):
        return [types.Descriptor(
            "example.clock", "Clock", "Examples", "Read execution time", "clock",
            ["main"], ["main"], False, '{"fields":[]}', False, [types.Capability.CLOCK],
        )]

    def output_ports(self, kind, config):
        return ["main"]

    def execute(self, kind, context):
        item = json.dumps({"ms": host.now_ms()})
        return types.NodeResult_Output([
            types.Outcome_Item(types.OutputItem("main", item, types.Source(port.port, index)))
            for port in context.inputs
            for index, _ in enumerate(json.loads(port.items))
        ])
