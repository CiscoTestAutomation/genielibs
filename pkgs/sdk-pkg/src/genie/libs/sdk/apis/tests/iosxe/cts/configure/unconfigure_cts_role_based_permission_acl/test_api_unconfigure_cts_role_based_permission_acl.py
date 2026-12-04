from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.cts.configure import (
    unconfigure_cts_role_based_permission_acl,
)


class TestUnconfigureCtsRoleBasedPermissionAcl(TestCase):

    def test_unconfigure_cts_role_based_permission_acl(self):
        device = Mock()
        unconfigure_cts_role_based_permission_acl(device, 2, 20, "acl1")
        self.assertEqual(
            device.configure.call_args.args[0],
            [
                "no cts role-based permission from 2 to 20 acl1",
                "no ip access-list role-based acl1",
            ],
        )
