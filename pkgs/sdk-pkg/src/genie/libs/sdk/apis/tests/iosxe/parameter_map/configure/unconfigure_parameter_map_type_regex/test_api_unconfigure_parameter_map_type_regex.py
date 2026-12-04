from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.parameter_map.configure import unconfigure_parameter_map_type_regex

class TestUnconfigureParameterMapTypeRegex(TestCase):
    def test_remove_regex_map(self):
        device = Mock()
        unconfigure_parameter_map_type_regex(device, 'para1')
        device.configure.assert_called_once_with('no parameter-map type regex para1')

    def test_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('error')
        with self.assertRaises(SubCommandFailure):
            unconfigure_parameter_map_type_regex(device, 'para1')
