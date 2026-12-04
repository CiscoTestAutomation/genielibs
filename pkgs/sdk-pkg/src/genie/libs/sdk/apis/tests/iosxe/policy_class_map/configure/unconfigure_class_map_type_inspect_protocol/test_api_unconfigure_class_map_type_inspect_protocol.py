from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.policy_class_map.configure import unconfigure_class_map_type_inspect_protocol

class TestUnconfigureClassMapTypeInspectProtocol(TestCase):
    def test_remove_rules_and_class(self):
        device = Mock()
        unconfigure_class_map_type_inspect_protocol(device, 'imap_l7', 'imap', ['invalid-command', 'login clear-text'])
        device.configure.assert_called_once_with(['class-map type inspect imap match-any imap_l7', 'no match invalid-command', 'no match login clear-text', 'exit', 'no class-map type inspect imap match-any imap_l7'])

    def test_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('error')
        with self.assertRaises(SubCommandFailure):
            unconfigure_class_map_type_inspect_protocol(device, 'imap_l7', 'imap')
