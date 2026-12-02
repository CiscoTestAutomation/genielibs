from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.offline_provisioning.configure import (
    configure_switch_provision,
)


class TestConfigureSwitchProvision(TestCase):

    def test_configure_switch_provision(self):
        device = Mock()
        result = configure_switch_provision(device, '3', 'c9300-24h')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'switch 3 provision c9300-24h'
        )
