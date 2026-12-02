from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ike.configure import (
    configure_crypto_isakmp_peer_aggressive,
    configure_crypto_isakmp_profile_settings,
    configure_isakmp_keyring_entries,
    disable_crypto_isakmp,
    unconfigure_crypto_isakmp_peer,
)


class TestConfigureCryptoIsakmpSuiteApis(TestCase):

    def setUp(self):
        self.device = Mock()

    def test_configure_isakmp_keyring_entries(self):
        configure_isakmp_keyring_entries(
            self.device,
            "cisco",
            [{"kind": "address", "identity": "2.2.2.22", "key": "cisco"}],
        )
        self.device.configure.assert_called_once_with([
            "crypto keyring cisco",
            "pre-shared-key address 2.2.2.22 key cisco",
            "exit",
        ])

    def test_configure_isakmp_profile_settings(self):
        configure_crypto_isakmp_profile_settings(
            self.device,
            "test",
            keyring="cisco",
            match_identity={
                "kind": "address", "identity": "2.2.2.22",
                "mask": "255.255.255.255",
            },
            qos_group=2,
        )
        self.device.configure.assert_called_once_with([
            "crypto isakmp profile test",
            "keyring cisco",
            "match identity address 2.2.2.22 255.255.255.255",
            "qos-group 2",
            "exit",
        ])

    def test_configure_aggressive_peer(self):
        configure_crypto_isakmp_peer_aggressive(
            self.device, "2.2.2.22", "cisco", "fqdn", "K1.cisco.com"
        )
        self.device.configure.assert_called_once_with([
            "crypto isakmp peer address 2.2.2.22",
            "set aggressive-mode password 0 cisco",
            "set aggressive-mode client-endpoint fqdn K1.cisco.com",
        ])

    def test_unconfigure_peer_and_disable_isakmp(self):
        unconfigure_crypto_isakmp_peer(self.device, "2.2.2.22")
        self.device.configure.assert_called_once_with([
            "no crypto isakmp peer address 2.2.2.22"
        ])
        self.device.reset_mock()
        disable_crypto_isakmp(self.device)
        self.device.configure.assert_called_once_with(["no crypto isakmp enable"])
