import unittest
from unittest import TestCase
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure

from genie.libs.sdk.apis.iosxe.mcast.configure import (
    unconfigure_multicast_statistics_preferred,
)


class TestUnconfigureMulticastStatisticsPreferred(TestCase):

    def test_unconfigure_multicast_statistics_preferred(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_multicast_statistics_preferred(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            "no platform multicast statistics preferred"
        )

    def test_configuration_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure("configuration failed")

        with self.assertRaisesRegex(
            SubCommandFailure, "Unconfigure multicast statistics preferred"
        ):
            unconfigure_multicast_statistics_preferred(device)


if __name__ == "__main__":
    unittest.main()
