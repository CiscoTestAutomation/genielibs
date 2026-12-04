import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    unconfigure_port_channel,
)


class TestUnconfigurePortChannel(TestCase):

    def test_unconfigure_port_channel(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_port_channel(
            device,
            "126",
        )

        self.assertIsNone(result)
        expected_commands = [
            "no interface Port-channel 126",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
