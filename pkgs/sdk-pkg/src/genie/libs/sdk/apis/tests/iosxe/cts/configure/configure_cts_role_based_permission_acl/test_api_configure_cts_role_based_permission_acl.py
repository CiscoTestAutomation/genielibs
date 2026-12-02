from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.cts.configure import (
    configure_cts_role_based_permission_acl,
)


class TestConfigureCtsRoleBasedPermissionAcl(TestCase):

    def test_configure_cts_role_based_permission_acl(self):
        device = Mock()
        configure_cts_role_based_permission_acl(
            device, 2, 20, "acl1", permission="permit",
            protocols=("icmp", "tcp", "udp"))
        self.assertEqual(
            device.configure.call_args.args[0],
            [
                "ip access-list role-based acl1",
                "permit icmp",
                "permit tcp",
                "permit udp",
                "exit",
                "cts role-based permission from 2 to 20 acl1",
            ],
        )

    def test_configure_deny_role_based_acl(self):
        device = Mock()
        configure_cts_role_based_permission_acl(
            device, 3, 30, "acl2", permission="deny",
            protocols=("icmp",))
        self.assertEqual(
            device.configure.call_args.args[0],
            [
                "ip access-list role-based acl2",
                "deny icmp",
                "exit",
                "cts role-based permission from 3 to 30 acl2",
            ],
        )
