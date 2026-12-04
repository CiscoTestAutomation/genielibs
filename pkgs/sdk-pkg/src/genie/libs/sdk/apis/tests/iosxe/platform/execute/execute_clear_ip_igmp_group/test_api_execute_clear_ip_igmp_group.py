import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_clear_ip_igmp_group,
)


class TestExecuteClearIpIgmpGroup(TestCase):

    def test_execute_clear_ip_igmp_group(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_clear_ip_igmp_group(
            device,
            "vlan 250",
        )

        self.assertIsNone(result)
        expected_commands = "clear ip igmp group vlan 250"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
