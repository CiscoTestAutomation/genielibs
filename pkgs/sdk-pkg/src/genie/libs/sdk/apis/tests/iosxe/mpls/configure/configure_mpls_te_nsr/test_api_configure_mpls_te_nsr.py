import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.mpls.configure import (
    configure_mpls_te_nsr,
)


class TestConfigureMplsTeNsr(TestCase):

    def test_configure_mpls_te_nsr(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_mpls_te_nsr(
            device,
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()
        commands = device.configure.call_args.args[0]
        self.assertIsInstance(commands, str)
        expected_commands = "mpls traffic-eng nsr"
        self.assertEqual(commands, expected_commands)
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
