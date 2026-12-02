import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.cts.configure import (
    configure_cts_sgt_inline,
    configure_crypto_ikev2_cts_sgt,
    unconfigure_crypto_ikev2_cts_sgt,
    configure_cts_role_based_enforcement_vrf,
    unconfigure_cts_role_based_enforcement_vrf,
    configure_interface_cts_role_based_sgt_map_sgt,
    unconfigure_interface_cts_role_based_sgt_map_sgt,
    unconfigure_cts_role_based_sgt_map_ip,
)


class TestSgaclTunnelApis(unittest.TestCase):

    def setUp(self):
        self.device = Mock()

    def test_configure_cts_sgt_inline(self):
        configure_cts_sgt_inline(self.device, "Tunnel1")
        self.device.configure.assert_called_once_with(
            ["interface Tunnel1", "cts sgt inline"])

    def test_configure_crypto_ikev2_cts_sgt(self):
        configure_crypto_ikev2_cts_sgt(self.device)
        self.device.configure.assert_called_once_with("crypto ikev2 cts sgt")

    def test_unconfigure_crypto_ikev2_cts_sgt(self):
        unconfigure_crypto_ikev2_cts_sgt(self.device)
        self.device.configure.assert_called_once_with(
            "no crypto ikev2 cts sgt")

    def test_configure_cts_role_based_enforcement_vrf(self):
        configure_cts_role_based_enforcement_vrf(self.device, "red")
        self.device.configure.assert_called_once_with(
            "cts role-based enforcement vrf red")

    def test_unconfigure_cts_role_based_enforcement_vrf(self):
        unconfigure_cts_role_based_enforcement_vrf(self.device, "red")
        self.device.configure.assert_called_once_with(
            "no cts role-based enforcement vrf red")

    def test_configure_interface_cts_role_based_sgt_map_sgt(self):
        configure_interface_cts_role_based_sgt_map_sgt(
            self.device, "GigabitEthernet3", 2)
        self.device.configure.assert_called_once_with([
            "interface GigabitEthernet3",
            "cts role-based sgt-map sgt 2",
        ])

    def test_unconfigure_interface_cts_role_based_sgt_map_sgt(self):
        unconfigure_interface_cts_role_based_sgt_map_sgt(
            self.device, "GigabitEthernet3", 2)
        self.device.configure.assert_called_once_with([
            "interface GigabitEthernet3",
            "no cts role-based sgt-map sgt 2",
        ])

    def test_unconfigure_cts_role_based_sgt_map_ip(self):
        unconfigure_cts_role_based_sgt_map_ip(self.device, "192.0.2.1")
        self.device.configure.assert_called_once_with(
            "no cts role-based sgt-map 192.0.2.1")


if __name__ == "__main__":
    unittest.main()
