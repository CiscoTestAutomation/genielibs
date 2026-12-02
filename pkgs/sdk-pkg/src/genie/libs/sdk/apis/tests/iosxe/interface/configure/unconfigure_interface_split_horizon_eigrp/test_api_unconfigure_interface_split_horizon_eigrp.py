import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    unconfigure_interface_split_horizon_eigrp,
)


class TestUnConfigureInterfaceSplitHorizonEigrp(TestCase):

    def test_unconfigure_interface_split_horizon_eigrp(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_interface_split_horizon_eigrp(
            device,
            "GigabitEthernet0/0/3",
            "10",
            "1",
        )

        self.assertIsNone(result)
        expected_commands = [
            "interface GigabitEthernet0/0/3",
            "no ipv6 split-horizon eigrp 10",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
