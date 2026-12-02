from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.interface.configure import configure_load_interval_on_interface


class TestConfigLoadInterval(TestCase):
    def test_configures_load_interval(self):
        device = Mock()
        configure_load_interval_on_interface(device, 'GigabitEthernet0/0', 30)
        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0', ' load-interval 30'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            configure_load_interval_on_interface(device, 'GigabitEthernet0/0', 30)
