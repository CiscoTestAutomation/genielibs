from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ipsec.configure import (
    configure_crypto_map_isakmp_profile,
    unconfigure_crypto_mib_ipsec_flowmib_history,
)


class TestConfigureCryptoMapIsakmpProfile(TestCase):

    def test_set_profile(self):
        device = Mock()
        configure_crypto_map_isakmp_profile(device, "testtag", 30, "test1")
        device.configure.assert_called_once_with([
            "crypto map testtag 30 ipsec-isakmp",
            "set isakmp-profile test1",
            "exit",
        ])

    def test_remove_profile(self):
        device = Mock()
        configure_crypto_map_isakmp_profile(
            device, "testtag", 30, "test1", remove_profile=True
        )
        device.configure.assert_called_once_with([
            "crypto map testtag 30 ipsec-isakmp",
            "no set isakmp-profile test1",
            "exit",
        ])

    def test_remove_flowmib_history(self):
        device = Mock()
        unconfigure_crypto_mib_ipsec_flowmib_history(
            device, tunnel_size=2, failure_size=2
        )
        device.configure.assert_called_once_with([
            "no crypto mib ipsec flowmib history tunnel size 2",
            "no crypto mib ipsec flowmib history failure size 2",
        ])
