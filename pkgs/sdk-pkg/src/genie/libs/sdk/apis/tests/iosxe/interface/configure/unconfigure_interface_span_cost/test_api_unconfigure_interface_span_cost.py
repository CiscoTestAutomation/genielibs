import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    unconfigure_interface_span_cost,
)


class TestUnconfigureInterfaceSpanCost(TestCase):

    def test_unconfigure_interface_span_cost(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_interface_span_cost(
            device,
            "Tw1/0/10",
        )

        self.assertIsNone(result)
        expected_commands = [
            "interface Tw1/0/10",
            "no spanning-tree cost",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
