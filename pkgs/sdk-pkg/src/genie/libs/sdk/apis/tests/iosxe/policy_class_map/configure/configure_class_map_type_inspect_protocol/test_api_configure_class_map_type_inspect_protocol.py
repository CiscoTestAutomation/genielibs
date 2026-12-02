from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.policy_class_map.configure import configure_class_map_type_inspect_protocol

class TestConfigureClassMapTypeInspectProtocol(TestCase):
    def test_multiple_match_rules(self):
        device = Mock()
        configure_class_map_type_inspect_protocol(device, 'imap_l7', 'imap', ['invalid-command', 'login clear-text'])
        device.configure.assert_called_once_with(['class-map type inspect imap match-any imap_l7', 'match invalid-command', 'match login clear-text'])

    def test_single_match_rule_and_match_all(self):
        device = Mock()
        configure_class_map_type_inspect_protocol(device, 'smtp_l7', 'smtp', 'cmd verb ehlo', 'match-all')
        device.configure.assert_called_once_with(['class-map type inspect smtp match-all smtp_l7', 'match cmd verb ehlo'])

    def test_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('error')
        with self.assertRaises(SubCommandFailure):
            configure_class_map_type_inspect_protocol(device, 'imap_l7', 'imap', 'invalid-command')
