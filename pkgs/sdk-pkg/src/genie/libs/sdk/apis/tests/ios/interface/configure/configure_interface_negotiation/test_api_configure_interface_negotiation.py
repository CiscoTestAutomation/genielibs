from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.interface.configure import configure_interface_negotiation


class TestConfigInterfaceNegotiation(TestCase):
    def test_configures_negotiation_auto(self):
        device = Mock()
        configure_interface_negotiation(device, 'GigabitEthernet0/0')
        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0', ' negotiation auto'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            configure_interface_negotiation(device, 'GigabitEthernet0/0')
