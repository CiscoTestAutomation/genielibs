import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ike.configure import (
    configure_isakmp_keyring,
    unconfigure_isakmp_keyring,
)


class TestIsakmpKeyring(unittest.TestCase):

    def test_configure_keyring_with_vrf(self):
        device = Mock()
        configure_isakmp_keyring(device, "gm", [{
            "address": "192.0.2.2", "mask": "255.255.255.255", "key": "cisco",
        }], vrf="BLUE")
        device.configure.assert_called_once_with([
            "crypto keyring gm vrf BLUE",
            "pre-shared-key address 192.0.2.2 255.255.255.255 key cisco",
        ])

    def test_unconfigure_keyring_with_vrf(self):
        device = Mock()
        unconfigure_isakmp_keyring(device, "gm", vrf="BLUE")
        device.configure.assert_called_once_with("no crypto keyring gm vrf BLUE")

    def test_configure_requires_entries(self):
        with self.assertRaises(ValueError):
            configure_isakmp_keyring(Mock(), "gm", [])


if __name__ == "__main__":
    unittest.main()
