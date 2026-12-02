import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_interface_path_selection_metric,
)


class TestConfigureInterfacePathSelectionMetric(TestCase):

    def test_configure_interface_path_selection_metric(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_interface_path_selection_metric(
            device,
            "Tunnel100",
            "igp",
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "interface Tunnel100",
            "tunnel mpls traffic-eng path-selection metric igp",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
