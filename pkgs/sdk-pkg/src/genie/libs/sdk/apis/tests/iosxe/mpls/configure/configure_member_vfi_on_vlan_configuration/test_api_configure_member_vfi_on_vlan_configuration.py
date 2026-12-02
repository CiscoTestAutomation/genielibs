import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_member_vfi_on_vlan_configuration,
)


class TestConfigureMemberVfiOnVlanConfiguration(TestCase):

    def test_configure_member_vfi_on_vlan_configuration(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_member_vfi_on_vlan_configuration(
            device,
            11,
            "vfi",
            "vfi11",
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "vlan configuration 11",
            "member vfi vfi11",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
