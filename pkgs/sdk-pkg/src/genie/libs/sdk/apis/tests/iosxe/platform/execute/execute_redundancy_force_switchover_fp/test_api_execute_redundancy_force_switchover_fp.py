from unittest import TestCase
from unittest.mock import Mock
from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_redundancy_force_switchover_fp,
)


class TestExecuteRedundancyForceSwitchoverFp(TestCase):

    def test_execute_redundancy_force_switchover_fp(self):
        self.device = Mock()
        self.device.execute.return_value = ""
        result = execute_redundancy_force_switchover_fp(self.device)
        self.assertEqual(result, "")
        self.assertEqual(
            self.device.execute.call_args[0][0],
            "redundancy force-switchover fp",
        )
