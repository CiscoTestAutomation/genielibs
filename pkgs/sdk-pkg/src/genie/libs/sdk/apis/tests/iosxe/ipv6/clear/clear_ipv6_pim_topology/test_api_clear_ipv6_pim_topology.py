import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ipv6.clear import (
    clear_ipv6_pim_topology,
)


class TestClearIpv6PimTopology(TestCase):

    def test_clear_ipv6_pim_topology(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_ipv6_pim_topology(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "clear ipv6 pim topology"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
