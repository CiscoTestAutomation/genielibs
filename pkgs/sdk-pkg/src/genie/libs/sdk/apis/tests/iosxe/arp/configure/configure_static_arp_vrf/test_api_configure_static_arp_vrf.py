import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.arp.configure import (
    configure_static_arp_vrf,
    unconfigure_static_arp_vrf,
)


class TestStaticArpVrf(unittest.TestCase):

    def test_configure_static_arp_vrf(self):
        device = Mock()
        configure_static_arp_vrf(device, "BLUE", "192.0.2.2", "0011.2233.4455")
        device.configure.assert_called_once_with(
            "arp vrf BLUE 192.0.2.2 0011.2233.4455 arpa")

    def test_unconfigure_static_arp_vrf(self):
        device = Mock()
        unconfigure_static_arp_vrf(device, "BLUE", "192.0.2.2", "0011.2233.4455")
        device.configure.assert_called_once_with(
            "no arp vrf BLUE 192.0.2.2 0011.2233.4455 arpa")


if __name__ == "__main__":
    unittest.main()
