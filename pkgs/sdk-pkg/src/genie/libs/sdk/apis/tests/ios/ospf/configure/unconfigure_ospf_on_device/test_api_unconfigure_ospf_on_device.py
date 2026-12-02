from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.ospf.configure import unconfigure_ospf_on_device


class TestUnconfigureOspf(TestCase):
    def test_removes_ospf_process(self):
        device = Mock()
        unconfigure_ospf_on_device(device, '1')
        device.configure.assert_called_once_with('no router ospf 1')

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            unconfigure_ospf_on_device(device, '1')
