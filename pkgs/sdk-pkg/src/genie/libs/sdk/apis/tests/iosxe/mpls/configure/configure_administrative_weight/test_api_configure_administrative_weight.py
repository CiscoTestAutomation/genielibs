import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_administrative_weight,
)


class TestConfigureAdministrativeWeight(TestCase):

    def test_configure_administrative_weight(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_administrative_weight(
            device,
            "Tunnel100",
            100,
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "interface Tunnel100",
            "mpls traffic-eng administrative-weight 100",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
