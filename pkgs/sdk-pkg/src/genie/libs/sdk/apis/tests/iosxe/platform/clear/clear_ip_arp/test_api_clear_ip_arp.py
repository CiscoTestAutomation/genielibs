import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    clear_ip_arp,
)


class TestClearIpArp(TestCase):

    def test_clear_ip_arp(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_ip_arp(
            device,
            "10.0.0.1",
        )

        self.assertIsNone(result)
        expected_commands = "clear ip arp 10.0.0.1"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
