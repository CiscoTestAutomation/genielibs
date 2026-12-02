import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_mpls_ldp_sync_under_ospf,
)


class TestConfigureMplsLdpSyncUnderOspf(TestCase):

    def test_configure_mpls_ldp_sync_under_ospf(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_mpls_ldp_sync_under_ospf(
            device,
            1,
            "3.3.3.3",
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, list)
        expected_commands = [
            "router ospf 1",
            "router-id 3.3.3.3",
            "mpls ldp sync",
        ]
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
