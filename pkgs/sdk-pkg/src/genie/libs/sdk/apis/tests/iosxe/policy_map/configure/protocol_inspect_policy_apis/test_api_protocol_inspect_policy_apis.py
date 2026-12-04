from unittest import TestCase
from unittest.mock import Mock

from unicon.core.errors import SubCommandFailure

from genie.libs.sdk.apis.iosxe.policy_map.configure import (
    configure_policy_map_type_inspect_protocol,
    configure_policy_map_type_inspect_service_policy,
    unconfigure_policy_map_type_inspect_protocol,
    unconfigure_policy_map_type_inspect_service_policy,
)


class TestProtocolInspectPolicyApis(TestCase):

    def setUp(self):
        self.device = Mock()

    def test_configure_protocol_inspect_policy(self):
        configure_policy_map_type_inspect_protocol(
            self.device, "smtp", "l7_policy", "l7_class"
        )
        self.device.configure.assert_called_once_with([
            "policy-map type inspect smtp l7_policy",
            "class type inspect smtp l7_class",
            "log",
        ])

    def test_unconfigure_protocol_inspect_policy(self):
        unconfigure_policy_map_type_inspect_protocol(
            self.device, "smtp", "l7_policy", "l7_class"
        )
        self.device.configure.assert_called_once_with([
            "policy-map type inspect smtp l7_policy",
            "no class type inspect smtp l7_class",
            "exit",
            "no policy-map type inspect smtp l7_policy",
        ])

    def test_configure_inspect_service_policy(self):
        configure_policy_map_type_inspect_service_policy(
            self.device, "l4_policy", "l4_class", "smtp", "l7_policy"
        )
        self.device.configure.assert_called_once_with([
            "policy-map type inspect l4_policy",
            "class type inspect l4_class",
            "service-policy smtp l7_policy",
        ])

    def test_unconfigure_inspect_service_policy(self):
        unconfigure_policy_map_type_inspect_service_policy(
            self.device, "l4_policy", "l4_class", "smtp", "l7_policy"
        )
        self.device.configure.assert_called_once_with([
            "policy-map type inspect l4_policy",
            "class type inspect l4_class",
            "no service-policy smtp l7_policy",
        ])

    def test_configure_protocol_inspect_policy_failure(self):
        self.device.configure.side_effect = SubCommandFailure("error")
        with self.assertRaises(SubCommandFailure):
            configure_policy_map_type_inspect_protocol(
                self.device, "smtp", "l7_policy", "l7_class"
            )
