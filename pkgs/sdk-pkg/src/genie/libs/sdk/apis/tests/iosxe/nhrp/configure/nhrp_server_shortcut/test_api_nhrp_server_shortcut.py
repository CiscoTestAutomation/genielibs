import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.nhrp.configure import (
    configure_ip_nhrp_server_only,
    configure_ip_nhrp_shortcut,
)


class TestNhrpServerShortcut(unittest.TestCase):

    def setUp(self):
        self.device = Mock()

    def test_configure_ip_nhrp_server_only(self):
        configure_ip_nhrp_server_only(self.device, "Tunnel1")
        self.device.configure.assert_called_once_with(
            ["interface Tunnel1", "ip nhrp server-only"])

    def test_configure_ip_nhrp_shortcut(self):
        configure_ip_nhrp_shortcut(self.device, "Tunnel1")
        self.device.configure.assert_called_once_with(
            ["interface Tunnel1", "ip nhrp shortcut"])


if __name__ == "__main__":
    unittest.main()
