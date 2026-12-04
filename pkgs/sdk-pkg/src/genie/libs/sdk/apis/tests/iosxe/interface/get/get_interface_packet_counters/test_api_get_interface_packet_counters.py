from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.get import get_interface_packet_counters


class TestGetInterfacePacketCounters(unittest.TestCase):

    def test_returns_parsed_counters(self):
        device = SimpleNamespace(
            name="pagent",
            parse=Mock(return_value={
                "GigabitEthernet0/0": {
                    "counters": {"in_pkts": 123, "out_pkts": 456}
                }
            }),
            execute=Mock(),
        )

        result = get_interface_packet_counters(device, "GigabitEthernet0/0")

        self.assertEqual(result, {"input": 123, "output": 456})
        device.execute.assert_not_called()

    def test_falls_back_for_pagent_counter_output(self):
        device = SimpleNamespace(
            name="pagent",
            parse=Mock(return_value={}),
            execute=Mock(return_value=(
                " 1,234 packets input, 100000 bytes\n"
                " 5,678 packets output, 200000 bytes\n"
            )),
        )

        result = get_interface_packet_counters(device, "GigabitEthernet0/0")

        self.assertEqual(result, {"input": 1234, "output": 5678})
        device.execute.assert_called_once_with(
            "show interfaces GigabitEthernet0/0"
        )

    def test_raises_when_fallback_output_has_no_counters(self):
        device = SimpleNamespace(
            name="pagent",
            parse=Mock(return_value={}),
            execute=Mock(return_value="GigabitEthernet0/0 is up"),
        )

        with self.assertRaisesRegex(RuntimeError, "Could not read"):
            get_interface_packet_counters(device, "GigabitEthernet0/0")
