import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_ldp_discovery_targeted_hello_accept,
)


class TestConfigureLdpDiscoveryTargetedHelloAccept(TestCase):

    def test_configure_ldp_discovery_targeted_hello_accept(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_ldp_discovery_targeted_hello_accept(
            device,
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "mpls ldp discovery targeted-hello accept",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
