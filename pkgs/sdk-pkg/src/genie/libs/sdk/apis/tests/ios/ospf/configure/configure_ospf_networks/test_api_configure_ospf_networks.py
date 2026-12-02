from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.ospf.configure import configure_ospf_networks


class TestConfigureOspfNetworks(TestCase):
    def test_configures_multiple_networks(self):
        device = Mock()
        configure_ospf_networks(device, '1', ['10.1.1.1', '10.2.2.2'],
                                '0.0.0.255', '0')
        device.configure.assert_called_once_with([
            'router ospf 1',
            ' network 10.1.1.1 0.0.0.255 area 0',
            ' network 10.2.2.2 0.0.0.255 area 0'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            configure_ospf_networks(device, '1', '10.1.1.1', '0.0.0.255', '0')
