import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.gdoi.configure import (
    configure_gdoi_registration_interface,
)


class TestGdoiRegistrationInterface(unittest.TestCase):

    def test_configure_key_server_interface(self):
        device = Mock()
        configure_gdoi_registration_interface(
            device, "getvpn", "Loopback3", ipv6_group=True)
        device.configure.assert_called_once_with([
            "crypto gdoi group ipv6 getvpn",
            "server local",
            "registration interface Loopback3",
        ])

    def test_configure_group_member_interface(self):
        device = Mock()
        configure_gdoi_registration_interface(
            device, "getvpn", "Loopback3", client_registration=True)
        device.configure.assert_called_once_with([
            "crypto gdoi group getvpn",
            "client registration interface Loopback3",
        ])


if __name__ == "__main__":
    unittest.main()
