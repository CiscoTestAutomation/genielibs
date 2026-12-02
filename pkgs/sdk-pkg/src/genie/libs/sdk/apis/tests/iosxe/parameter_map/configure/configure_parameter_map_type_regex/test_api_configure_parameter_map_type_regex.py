from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.parameter_map.configure import configure_parameter_map_type_regex

class TestConfigureParameterMapTypeRegex(TestCase):
    def test_multiple_patterns(self):
        device = Mock()
        configure_parameter_map_type_regex(device, 'para1', ['foo.*', 'bar[0-9]+'])
        device.configure.assert_called_once_with(['parameter-map type regex para1', 'pattern foo.*', 'pattern bar[0-9]+'])

    def test_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('error')
        with self.assertRaises(SubCommandFailure):
            configure_parameter_map_type_regex(device, 'para1', 'foo.*')
